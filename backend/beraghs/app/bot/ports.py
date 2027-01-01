from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol


@dataclass(slots=True)
class BotSessionRecord:
    telegram_id: int
    last_menu_message_id: int | None
    last_topic_thread_id: int | None
    awaiting_receipt_order_id: str | None
    awaiting_reject_order_id: str | None
    step_key: str | None
    step_payload_json: dict[str, Any] | None
    updated_at: datetime


class BotSessionRepositoryPort(Protocol):
    async def get(self, telegram_id: int) -> BotSessionRecord | None: ...
    async def save(self, session: BotSessionRecord) -> None: ...
