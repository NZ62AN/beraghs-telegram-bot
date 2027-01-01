from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from beraghs.shared.db.postgres_uow import PostgresUnitOfWork
from beraghs.shared.kernel.ports import TransactionContext

from ..application.ports import (
    NotificationEventType,
    NotificationOutboxPort,
    NotificationOutboxRecord,
)


def _row_to_event(row: dict[str, Any]) -> NotificationOutboxRecord:
    payload = row["payload_json"]
    if isinstance(payload, str):
        payload = json.loads(payload)
    return NotificationOutboxRecord(
        id=str(row["id"]),
        event_type=row["event_type"],
        recipient_user_id=str(row["recipient_user_id"]),
        payload_json=dict(payload),
        status=row["status"],
        attempts=int(row["attempts"]),
        last_error=row["last_error"],
        created_at=row["created_at"],
        sent_at=row["sent_at"],
    )


class PostgresNotificationOutbox(NotificationOutboxPort):
    def __init__(self, uow: PostgresUnitOfWork) -> None:
        self._uow = uow

    async def enqueue(
        self,
        *,
        event_id: str,
        event_type: NotificationEventType,
        recipient_user_id: str,
        payload_json: dict[str, Any],
        created_at: datetime,
        tx: TransactionContext | None = None,
    ) -> None:
        sql = """
            INSERT INTO notification_events (
                id, event_type, recipient_user_id, payload_json, status, attempts, created_at
            )
            VALUES (%s, %s, %s, %s::jsonb, 'PENDING', 0, %s)
        """
        params = (event_id, event_type, recipient_user_id, json.dumps(payload_json), created_at)

        async def _exec(conn: Any) -> None:
            async with conn.cursor() as cur:
                await cur.execute(sql, params)

        if tx is not None:
            await _exec(tx.token)
            return
        async with await self._uow.open_connection() as conn:
            await _exec(conn)

    async def list_pending(self, limit: int) -> list[NotificationOutboxRecord]:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                SELECT id, event_type, recipient_user_id, payload_json,
                       status, attempts, last_error, created_at, sent_at
                FROM notification_events
                WHERE status = 'PENDING'
                ORDER BY created_at ASC
                LIMIT %s
                """,
                (limit,),
            )
            return [_row_to_event(r) for r in await cur.fetchall()]

    async def mark_sent(self, event_id: str, sent_at: datetime) -> None:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE notification_events
                SET status = 'SENT', attempts = attempts + 1, sent_at = %s, last_error = NULL
                WHERE id = %s
                """,
                (sent_at, event_id),
            )

    async def mark_failed(self, event_id: str, error: str) -> None:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE notification_events
                SET status = CASE WHEN attempts + 1 >= 5 THEN 'FAILED' ELSE 'PENDING' END,
                    attempts = attempts + 1,
                    last_error = %s
                WHERE id = %s
                """,
                (error[:1000], event_id),
            )
