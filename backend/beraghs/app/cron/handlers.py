from __future__ import annotations

import hmac
from dataclasses import dataclass
from typing import Any

from beraghs.app.bot.router import BotUpdateRouter
from beraghs.modules.notifications.application.use_cases import (
    DispatchPendingNotificationsUseCase,
)
from beraghs.shared.config.container import AppContainer
from beraghs.shared.config.env import AppEnv


@dataclass(frozen=True, slots=True)
class HttpResponse:
    status_code: int
    body: dict[str, Any]


def _secret_matches(provided: str | None, expected: str) -> bool:
    if not provided or not expected:
        return False
    return hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


async def handle_webhook_request(
    *,
    headers: dict[str, str],
    payload: dict[str, Any],
    env: AppEnv,
    router: BotUpdateRouter,
) -> HttpResponse:
    """POST /api/bot/webhook protected by constant-time Telegram secret token."""
    provided = headers.get("x-telegram-bot-api-secret-token") or headers.get(
        "X-Telegram-Bot-Api-Secret-Token"
    )
    if not _secret_matches(provided, env.TELEGRAM_WEBHOOK_SECRET):
        return HttpResponse(status_code=401, body={"ok": False, "error": "unauthorized"})

    await router.handle_update(payload)
    return HttpResponse(status_code=200, body={"ok": True})


async def handle_cron_notifications_request(
    *,
    headers: dict[str, str],
    env: AppEnv,
    container: AppContainer,
    limit: int = 20,
) -> HttpResponse:
    """GET /api/cron/notifications protected by Bearer CRON_SECRET."""
    auth_header = headers.get("authorization") or headers.get("Authorization") or ""
    if not auth_header.startswith("Bearer "):
        return HttpResponse(status_code=401, body={"ok": False, "error": "unauthorized"})
    token = auth_header[len("Bearer ") :].strip()
    if not _secret_matches(token, env.CRON_SECRET):
        return HttpResponse(status_code=401, body={"ok": False, "error": "unauthorized"})

    summary = await DispatchPendingNotificationsUseCase(
        outbox=container.outbox,
        users=container.users,
        sender=container.sender,
        clock=container.clock,
    ).execute(limit=limit)

    return HttpResponse(
        status_code=200,
        body={
            "ok": True,
            "sent": summary.sent_count,
            "failed": summary.failed_count,
            "skipped": summary.skipped_count,
        },
    )


def handle_health_request() -> HttpResponse:
    """GET /api/health returning minimal readiness status with zero secrets or PII."""
    return HttpResponse(status_code=200, body={"ok": True, "service": "beraghs-bot"})
