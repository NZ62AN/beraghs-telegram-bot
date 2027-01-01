from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

ButtonStyle = Literal["primary", "success", "danger"]


@dataclass(frozen=True, slots=True)
class InlineButton:
    text: str
    callback_data: str | None = None
    copy_text: str | None = None
    style: ButtonStyle | None = None

    def to_telegram_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"text": self.text}
        if self.callback_data is not None:
            payload["callback_data"] = self.callback_data
        if self.copy_text is not None:
            payload["copy_text"] = {"text": self.copy_text}
        if self.style is not None:
            payload["style"] = self.style
        return payload


InlineKeyboard = list[list[InlineButton]]


@dataclass(frozen=True, slots=True)
class TelegramApiCall:
    method: str
    payload: dict[str, Any]


class TelegramGatewayPort(Protocol):
    async def send_chat_action(self, chat_id: int, action: str) -> None: ...
    async def set_message_reaction(self, chat_id: int, message_id: int, emoji: str) -> None: ...
    async def answer_callback_query(
        self, callback_query_id: str, text: str | None = None, show_alert: bool = False
    ) -> None: ...
    async def send_message(
        self,
        *,
        chat_id: int,
        text_html: str,
        keyboard: InlineKeyboard | None = None,
        protect_content: bool = False,
        message_effect_id: str | None = None,
        message_thread_id: int | None = None,
    ) -> int: ...
    async def edit_message_text(
        self,
        *,
        chat_id: int,
        message_id: int,
        text_html: str,
        keyboard: InlineKeyboard | None = None,
    ) -> None: ...
    async def send_document(
        self,
        *,
        chat_id: int,
        filename: str,
        data: bytes,
        caption_html: str,
    ) -> int: ...


@dataclass(slots=True)
class FakeTelegramGateway(TelegramGatewayPort):
    calls: list[TelegramApiCall] = field(default_factory=list)
    _next_message_id: int = 100

    async def send_chat_action(self, chat_id: int, action: str) -> None:
        self.calls.append(TelegramApiCall("sendChatAction", {"chat_id": chat_id, "action": action}))

    async def set_message_reaction(self, chat_id: int, message_id: int, emoji: str) -> None:
        self.calls.append(
            TelegramApiCall(
                "setMessageReaction",
                {"chat_id": chat_id, "message_id": message_id, "reaction": [{"type": "emoji", "emoji": emoji}]},
            )
        )

    async def answer_callback_query(
        self, callback_query_id: str, text: str | None = None, show_alert: bool = False
    ) -> None:
        self.calls.append(
            TelegramApiCall(
                "answerCallbackQuery",
                {"callback_query_id": callback_query_id, "text": text, "show_alert": show_alert},
            )
        )

    async def send_message(
        self,
        *,
        chat_id: int,
        text_html: str,
        keyboard: InlineKeyboard | None = None,
        protect_content: bool = False,
        message_effect_id: str | None = None,
        message_thread_id: int | None = None,
    ) -> int:
        self._next_message_id += 1
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": text_html,
            "parse_mode": "HTML",
            "protect_content": protect_content,
        }
        if keyboard is not None:
            payload["reply_markup"] = {
                "inline_keyboard": [[btn.to_telegram_dict() for btn in row] for row in keyboard]
            }
        if message_effect_id is not None:
            payload["message_effect_id"] = message_effect_id
        if message_thread_id is not None:
            payload["message_thread_id"] = message_thread_id
        self.calls.append(TelegramApiCall("sendMessage", payload))
        return self._next_message_id

    async def edit_message_text(
        self,
        *,
        chat_id: int,
        message_id: int,
        text_html: str,
        keyboard: InlineKeyboard | None = None,
    ) -> None:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text_html,
            "parse_mode": "HTML",
        }
        if keyboard is not None:
            payload["reply_markup"] = {
                "inline_keyboard": [[btn.to_telegram_dict() for btn in row] for row in keyboard]
            }
        self.calls.append(TelegramApiCall("editMessageText", payload))

    async def send_document(
        self,
        *,
        chat_id: int,
        filename: str,
        data: bytes,
        caption_html: str,
    ) -> int:
        self._next_message_id += 1
        self.calls.append(
            TelegramApiCall(
                "sendDocument",
                {
                    "chat_id": chat_id,
                    "filename": filename,
                    "size_bytes": len(data),
                    "caption": caption_html,
                    "parse_mode": "HTML",
                },
            )
        )
        return self._next_message_id

    def last_text(self) -> str:
        for call in reversed(self.calls):
            if call.method in ("sendMessage", "editMessageText"):
                return str(call.payload.get("text", ""))
        return ""
