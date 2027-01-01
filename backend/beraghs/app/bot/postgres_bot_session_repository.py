from __future__ import annotations

import json

from beraghs.shared.db.postgres_uow import PostgresUnitOfWork

from .ports import BotSessionRecord, BotSessionRepositoryPort


class PostgresBotSessionRepository(BotSessionRepositoryPort):
    def __init__(self, uow: PostgresUnitOfWork) -> None:
        self._uow = uow

    async def get(self, telegram_id: int) -> BotSessionRecord | None:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                SELECT telegram_id, last_menu_message_id, last_topic_thread_id,
                       awaiting_receipt_order_id, awaiting_reject_order_id,
                       step_key, step_payload_json, updated_at
                FROM bot_sessions
                WHERE telegram_id = %s
                """,
                (telegram_id,),
            )
            row = await cur.fetchone()
            if row is None:
                return None
            payload = row["step_payload_json"]
            if isinstance(payload, str):
                payload = json.loads(payload)
            return BotSessionRecord(
                telegram_id=int(row["telegram_id"]),
                last_menu_message_id=int(row["last_menu_message_id"])
                if row["last_menu_message_id"] is not None
                else None,
                last_topic_thread_id=int(row["last_topic_thread_id"])
                if row["last_topic_thread_id"] is not None
                else None,
                awaiting_receipt_order_id=str(row["awaiting_receipt_order_id"])
                if row["awaiting_receipt_order_id"]
                else None,
                awaiting_reject_order_id=str(row["awaiting_reject_order_id"])
                if row["awaiting_reject_order_id"]
                else None,
                step_key=row["step_key"],
                step_payload_json=dict(payload) if payload is not None else None,
                updated_at=row["updated_at"],
            )

    async def save(self, session: BotSessionRecord) -> None:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO bot_sessions (
                    telegram_id, last_menu_message_id, last_topic_thread_id,
                    awaiting_receipt_order_id, awaiting_reject_order_id,
                    step_key, step_payload_json, updated_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s)
                ON CONFLICT (telegram_id) DO UPDATE SET
                    last_menu_message_id = EXCLUDED.last_menu_message_id,
                    last_topic_thread_id = EXCLUDED.last_topic_thread_id,
                    awaiting_receipt_order_id = EXCLUDED.awaiting_receipt_order_id,
                    awaiting_reject_order_id = EXCLUDED.awaiting_reject_order_id,
                    step_key = EXCLUDED.step_key,
                    step_payload_json = EXCLUDED.step_payload_json,
                    updated_at = EXCLUDED.updated_at
                """,
                (
                    session.telegram_id,
                    session.last_menu_message_id,
                    session.last_topic_thread_id,
                    session.awaiting_receipt_order_id,
                    session.awaiting_reject_order_id,
                    session.step_key,
                    json.dumps(session.step_payload_json)
                    if session.step_payload_json is not None
                    else None,
                    session.updated_at,
                ),
            )
