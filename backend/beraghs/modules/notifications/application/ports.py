from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Protocol

from beraghs.shared.kernel.ports import TransactionContext

NotificationEventType = Literal[
    "ORDER_CREATED",
    "RECEIPT_RECEIVED",
    "PAYMENT_APPROVED",
    "PAYMENT_REJECTED",
    "ACCESS_REVOKED",
    "NEW_LESSON_PUBLISHED",
    "ADMIN_NEW_RECEIPT",
]


@dataclass(slots=True)
class NotificationOutboxRecord:
    id: str
    event_type: NotificationEventType
    recipient_user_id: str
    payload_json: dict[str, Any]
    status: Literal["PENDING", "SENT", "FAILED"]
    attempts: int
    last_error: str | None
    created_at: datetime
    sent_at: datetime | None


class NotificationOutboxPort(Protocol):
    async def enqueue(
        self,
        *,
        event_id: str,
        event_type: NotificationEventType,
        recipient_user_id: str,
        payload_json: dict[str, Any],
        created_at: datetime,
        tx: TransactionContext | None = None,
    ) -> None: ...
    async def list_pending(self, limit: int) -> list[NotificationOutboxRecord]: ...
    async def mark_sent(self, event_id: str, sent_at: datetime) -> None: ...
    async def mark_failed(self, event_id: str, error: str) -> None: ...


class NotificationSenderPort(Protocol):
    async def send(self, event: NotificationOutboxRecord, recipient_telegram_id: int) -> None: ...
