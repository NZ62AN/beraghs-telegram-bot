from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from beraghs.app.bot.router import BotUpdateRouter
from beraghs.app.bot.telegram_gateway import TelegramGatewayPort
from beraghs.shared.config.container import AppContainer
from beraghs.shared.config.env import AppEnv

from .handlers import (
    HttpResponse,
    handle_cron_notifications_request,
    handle_health_request,
    handle_webhook_request,
)


@dataclass(slots=True)
class BeraghsHttpApp:
    """Framework-agnostic ASGI/Vercel dispatcher for webhook, cron, and health routes."""

    env: AppEnv
    container: AppContainer
    gateway: TelegramGatewayPort

    async def route(
        self,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> HttpResponse:
        hdrs = headers or {}
        if method == "GET" and path == "/api/health":
            return handle_health_request()
        if method == "GET" and path == "/api/cron/notifications":
            return await handle_cron_notifications_request(
                headers=hdrs, env=self.env, container=self.container
            )
        if method == "POST" and path == "/api/bot/webhook":
            router = BotUpdateRouter(self.container, self.gateway)
            return await handle_webhook_request(
                headers=hdrs, payload=json_body or {}, env=self.env, router=router
            )
        return HttpResponse(status_code=404, body={"ok": False, "error": "not_found"})
