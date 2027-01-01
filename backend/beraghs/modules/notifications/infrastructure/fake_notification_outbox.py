from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from typing import Any

from beraghs.shared.fakes.fake_unit_of_work import FakeUnitOfWork
from beraghs.shared.kernel.errors import NotFoundError
from beraghs.shared.kernel.ports import TransactionContext

from ..application.ports import (
    NotificationEventType,
    NotificationOutboxPort,
    NotificationOutboxRecord,
    NotificationSenderPort,
)


def _clone_event(event: NotificationOutboxRecord) -> NotificationOutboxRecord:
    return replace(event, payload_json=dict(event.payload_json))


class FakeNotificationOutbox(NotificationOutboxPort):
    def __init__(self, uow: FakeUnitOfWork | None = None) -> None:
        self._store: dict[str, NotificationOutboxRecord] = {}
        if uow is not None:
            uow.register(self)

    def snapshot(self) -> Callable[[], None]:
        copy = {k: _clone_event(v) for k, v in self._store.items()}

        def _restore() -> None:
            self._store.clear()
            self._store.update(copy)

        return _restore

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
        self._store[event_id] = NotificationOutboxRecord(
            id=event_id,
            event_type=event_type,
            recipient_user_id=recipient_user_id,
            payload_json=dict(payload_json),
            status="PENDING",
            attempts=0,
            last_error=None,
            created_at=created_at,
            sent_at=None,
        )

    async def list_pending(self, limit: int) -> list[NotificationOutboxRecord]:
        pending = [e for e in self._store.values() if e.status == "PENDING"]
        pending.sort(key=lambda e: e.created_at)
        return [_clone_event(e) for e in pending[:limit]]

    async def mark_sent(self, event_id: str, sent_at: datetime) -> None:
        existing = self._store.get(event_id)
        if existing is None:
            raise NotFoundError("NotificationOutbox", event_id)
        self._store[event_id] = replace(
            existing, status="SENT", attempts=existing.attempts + 1, sent_at=sent_at, last_error=None
        )

    async def mark_failed(self, event_id: str, error: str) -> None:
        existing = self._store.get(event_id)
        if existing is None:
            raise NotFoundError("NotificationOutbox", event_id)
        attempts = existing.attempts + 1
        self._store[event_id] = replace(
            existing,
            status="FAILED" if attempts >= 5 else "PENDING",
            attempts=attempts,
            last_error=error,
        )

    def get_by_id(self, event_id: str) -> NotificationOutboxRecord | None:
        found = self._store.get(event_id)
        return _clone_event(found) if found else None


class FakeNotificationSender(NotificationSenderPort):
    def __init__(self) -> None:
        self.sent: list[tuple[NotificationOutboxRecord, int]] = []
        self.fail_next_count = 0
        self.failure_message = "Simulated Telegram 429 rate limit"

    async def send(self, event: NotificationOutboxRecord, recipient_telegram_id: int) -> None:
        if self.fail_next_count > 0:
            self.fail_next_count -= 1
            raise RuntimeError(self.failure_message)
        self.sent.append((_clone_event(event), recipient_telegram_id))
