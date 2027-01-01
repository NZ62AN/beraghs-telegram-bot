from __future__ import annotations

import html
from dataclasses import dataclass

from beraghs.modules.identity.application.ports import UserRepositoryPort
from beraghs.shared.kernel.ports import ClockPort

from .ports import (
    NotificationEventType,
    NotificationOutboxPort,
    NotificationOutboxRecord,
    NotificationSenderPort,
)

# Product privacy rule: Instructors NEVER receive student purchase/payment notifications.
_BLOCKED_FOR_INSTRUCTOR: frozenset[NotificationEventType] = frozenset(
    {
        "ORDER_CREATED",
        "RECEIPT_RECEIVED",
        "PAYMENT_APPROVED",
        "PAYMENT_REJECTED",
        "ACCESS_REVOKED",
        "ADMIN_NEW_RECEIPT",
    }
)


@dataclass(frozen=True, slots=True)
class DispatchSummary:
    sent_count: int
    failed_count: int
    skipped_count: int


def render_notification_html(event: NotificationOutboxRecord) -> str:
    """Safely escapes all dynamic payload values for Telegram HTML parse_mode."""
    order_no = html.escape(str(event.payload_json.get("order_number", "")))
    reason = html.escape(str(event.payload_json.get("reason", "")))

    if event.event_type == "PAYMENT_APPROVED":
        return f"✅ پرداخت سفارش <code>{order_no}</code> تأیید شد و دسترسی دائمی دوره فعال گردید."
    if event.event_type == "PAYMENT_REJECTED":
        return f"❌ رسید سفارش <code>{order_no}</code> رد شد.\nعلت: {reason}"
    if event.event_type == "RECEIPT_RECEIVED":
        return f"🧾 رسید سفارش <code>{order_no}</code> ثبت شد و در صف بررسی مدیر قرار گرفت."
    if event.event_type == "ACCESS_REVOKED":
        return f"⚠️ دسترسی شما به دوره لغو شد.\nعلت: {reason}"
    if event.event_type == "NEW_LESSON_PUBLISHED":
        return "🎬 درس جدید به یکی از دوره‌های شما اضافه شد."
    return f"ℹ️ اعلان سیستم ({html.escape(event.event_type)})"


class DispatchPendingNotificationsUseCase:
    def __init__(
        self,
        *,
        outbox: NotificationOutboxPort,
        users: UserRepositoryPort,
        sender: NotificationSenderPort,
        clock: ClockPort,
    ) -> None:
        self._outbox = outbox
        self._users = users
        self._sender = sender
        self._clock = clock

    async def execute(self, limit: int = 20) -> DispatchSummary:
        pending = await self._outbox.list_pending(limit)
        sent_count = 0
        failed_count = 0
        skipped_count = 0

        for event in pending:
            recipient = await self._users.find_by_id(event.recipient_user_id)
            if recipient is None:
                await self._outbox.mark_failed(event.id, "Recipient user not found")
                failed_count += 1
                continue

            if recipient.role == "INSTRUCTOR" and event.event_type in _BLOCKED_FOR_INSTRUCTOR:
                await self._outbox.mark_sent(event.id, self._clock.now())
                skipped_count += 1
                continue

            try:
                await self._sender.send(event, recipient.telegram_id)
                await self._outbox.mark_sent(event.id, self._clock.now())
                sent_count += 1
            except Exception as exc:  # noqa: BLE001 — keep event pending for retry
                await self._outbox.mark_failed(event.id, str(exc))
                failed_count += 1

        return DispatchSummary(
            sent_count=sent_count,
            failed_count=failed_count,
            skipped_count=skipped_count,
        )
