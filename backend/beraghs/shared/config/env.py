from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

from ..kernel.errors import ValidationError
from ..kernel.value_objects import TelegramId, parse_telegram_id

_REQUIRED_KEYS = (
    "TELEGRAM_BOT_TOKEN",
    "DATABASE_URL",
    "TELEGRAM_VAULT_CHANNEL_ID",
    "TELEGRAM_WEBHOOK_SECRET",
    "CRON_SECRET",
    "ADMIN_TELEGRAM_IDS",
)


@dataclass(frozen=True, slots=True)
class AppEnv:
    TELEGRAM_BOT_TOKEN: str
    DATABASE_URL: str
    TELEGRAM_VAULT_CHANNEL_ID: int
    TELEGRAM_WEBHOOK_SECRET: str
    CRON_SECRET: str
    ADMIN_TELEGRAM_IDS: tuple[TelegramId, ...]


def parse_app_env(raw: Mapping[str, str | None]) -> AppEnv:
    """Validate required env var names without echoing secret values or bank details."""
    missing = [key for key in _REQUIRED_KEYS if not raw.get(key) or not raw[key].strip()]  # type: ignore[union-attr]
    if missing:
        raise ValidationError(f"Missing required environment variable(s): {', '.join(missing)}.")

    vault_raw = raw["TELEGRAM_VAULT_CHANNEL_ID"].strip()  # type: ignore[union-attr]
    if not re.fullmatch(r"-?\d+", vault_raw):
        raise ValidationError(
            "TELEGRAM_VAULT_CHANNEL_ID must be a numeric Telegram channel ID (e.g. -100...)."
        )

    admin_tokens = [entry.strip() for entry in raw["ADMIN_TELEGRAM_IDS"].split(",") if entry.strip()]  # type: ignore[union-attr]
    if not admin_tokens:
        raise ValidationError("ADMIN_TELEGRAM_IDS must contain at least one Telegram user ID.")

    database_url = raw["DATABASE_URL"].strip()  # type: ignore[union-attr]
    if not database_url.startswith(("postgres://", "postgresql://")):
        raise ValidationError("DATABASE_URL must be a PostgreSQL connection string.")

    return AppEnv(
        TELEGRAM_BOT_TOKEN=raw["TELEGRAM_BOT_TOKEN"].strip(),  # type: ignore[union-attr]
        DATABASE_URL=database_url,
        TELEGRAM_VAULT_CHANNEL_ID=int(vault_raw),
        TELEGRAM_WEBHOOK_SECRET=raw["TELEGRAM_WEBHOOK_SECRET"].strip(),  # type: ignore[union-attr]
        CRON_SECRET=raw["CRON_SECRET"].strip(),  # type: ignore[union-attr]
        ADMIN_TELEGRAM_IDS=tuple(parse_telegram_id(token) for token in admin_tokens),
    )
