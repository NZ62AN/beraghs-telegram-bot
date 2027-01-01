from __future__ import annotations

import asyncio
import json
import mimetypes
import re
import urllib.error
import urllib.request
import uuid
from typing import Any

from beraghs.modules.learning.application.ports import MediaStoragePort, SendProtectedAssetRequest
from beraghs.modules.notifications.application.ports import (
    NotificationOutboxRecord,
    NotificationSenderPort,
)
from beraghs.modules.notifications.application.use_cases import render_notification_html

from .telegram_gateway import InlineKeyboard, TelegramGatewayPort


def _sanitize_filename(filename: str) -> str:
    cleaned = re.sub(r'[\r\n"\\/]+', "_", filename).strip()
    return cleaned or "report.bin"


def _decode_json_object(raw: bytes, method: str) -> dict[str, Any]:
    parsed: Any = json.loads(raw.decode("utf-8"))
    if not isinstance(parsed, dict):
        raise TypeError(f"Telegram API {method} returned non-object JSON payload.")
    return {str(k): v for k, v in parsed.items()}


def build_multipart_document_payload(
    *,
    chat_id: int,
    filename: str,
    data: bytes,
    caption_html: str,
    boundary: str | None = None,
) -> tuple[str, bytes]:
    """Builds a CRLF-safe RFC 7578 multipart/form-data body for Telegram sendDocument."""
    bound = boundary or f"beraghs-{uuid.uuid4().hex}"
    safe_name = _sanitize_filename(filename)
    content_type = mimetypes.guess_type(safe_name)[0] or "application/octet-stream"

    parts: list[bytes] = []

    def _add_field(name: str, value: str) -> None:
        parts.append(
            (
                f"--{bound}\r\n"
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
                f"{value}\r\n"
            ).encode()
        )

    _add_field("chat_id", str(chat_id))
    _add_field("parse_mode", "HTML")
    if caption_html:
        _add_field("caption", caption_html)

    parts.append(
        (
            f"--{bound}\r\n"
            f'Content-Disposition: form-data; name="document"; filename="{safe_name}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n"
        ).encode()
        + data
        + b"\r\n"
    )
    parts.append(f"--{bound}--\r\n".encode())
    return f"multipart/form-data; boundary={bound}", b"".join(parts)


class TelegramBotApiClient(TelegramGatewayPort, MediaStoragePort, NotificationSenderPort):
    """Zero-dependency Telegram Bot API 10.5 HTTP client (urllib) with Vault & protect_content."""

    def __init__(self, bot_token: str, api_base: str = "https://api.telegram.org") -> None:
        self._bot_token = bot_token
        self._api_base = api_base.rstrip("/")

    def build_url(self, method: str) -> str:
        return f"{self._api_base}/bot{self._bot_token}/{method}"

    def _post_json_sync(self, method: str, payload: dict[str, Any]) -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.build_url(method),
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return _decode_json_object(resp.read(), method)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            raise RuntimeError(f"Telegram API {method} failed ({exc.code}): {detail}") from exc

    async def call(self, method: str, payload: dict[str, Any]) -> dict[str, Any]:
        result = await asyncio.to_thread(self._post_json_sync, method, payload)
        if not result.get("ok"):
            raise RuntimeError(f"Telegram API {method} returned ok=false: {result.get('description')}")
        return result

    async def send_chat_action(self, chat_id: int, action: str) -> None:
        await self.call("sendChatAction", {"chat_id": chat_id, "action": action})

    async def set_message_reaction(self, chat_id: int, message_id: int, emoji: str) -> None:
        await self.call(
            "setMessageReaction",
            {
                "chat_id": chat_id,
                "message_id": message_id,
                "reaction": [{"type": "emoji", "emoji": emoji}],
            },
        )

    async def answer_callback_query(
        self, callback_query_id: str, text: str | None = None, show_alert: bool = False
    ) -> None:
        payload: dict[str, Any] = {
            "callback_query_id": callback_query_id,
            "show_alert": show_alert,
        }
        if text is not None:
            payload["text"] = text
        await self.call("answerCallbackQuery", payload)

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
        res = await self.call("sendMessage", payload)
        return int(res["result"]["message_id"])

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
        await self.call("editMessageText", payload)

    def _post_multipart_sync(self, method: str, content_type: str, body: bytes) -> dict[str, Any]:
        req = urllib.request.Request(
            self.build_url(method),
            data=body,
            headers={"Content-Type": content_type},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return _decode_json_object(resp.read(), method)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            raise RuntimeError(f"Telegram API {method} failed ({exc.code}): {detail}") from exc

    async def send_document(
        self,
        *,
        chat_id: int,
        filename: str,
        data: bytes,
        caption_html: str,
    ) -> int:
        content_type, body = build_multipart_document_payload(
            chat_id=chat_id,
            filename=filename,
            data=data,
            caption_html=caption_html,
        )
        result = await asyncio.to_thread(self._post_multipart_sync, "sendDocument", content_type, body)
        if not result.get("ok"):
            raise RuntimeError(f"Telegram API sendDocument returned ok=false: {result.get('description')}")
        return int(result["result"]["message_id"])

    async def deliver_protected_asset(self, req: SendProtectedAssetRequest) -> int:
        """Copies media from the private Telegram Vault channel strictly with protect_content=True."""
        if req.protect_content is not True:
            raise ValueError("protect_content must always be True for paid media delivery.")

        asset = req.asset
        if asset.vault_channel_id is not None and asset.vault_message_id is not None:
            res = await self.call(
                "copyMessage",
                {
                    "chat_id": req.chat_id,
                    "from_chat_id": asset.vault_channel_id,
                    "message_id": asset.vault_message_id,
                    "caption": req.caption_html,
                    "parse_mode": "HTML",
                    "protect_content": True,
                },
            )
            return int(res["result"]["message_id"])

        if asset.telegram_file_id and asset.asset_type == "VIDEO":
            res = await self.call(
                "sendVideo",
                {
                    "chat_id": req.chat_id,
                    "video": asset.telegram_file_id,
                    "caption": req.caption_html,
                    "parse_mode": "HTML",
                    "protect_content": True,
                },
            )
            return int(res["result"]["message_id"])

        return await self.send_message(
            chat_id=req.chat_id,
            text_html=req.caption_html or (asset.text_content or ""),
            protect_content=True,
        )

    async def send(self, event: NotificationOutboxRecord, recipient_telegram_id: int) -> None:
        text_html = render_notification_html(event)
        await self.send_message(chat_id=recipient_telegram_id, text_html=text_html)
