from __future__ import annotations

from beraghs.shared.kernel.errors import AccessDeniedError, ValidationError
from beraghs.shared.kernel.types import Role
from beraghs.shared.kernel.value_objects import parse_telegram_id

from .ports import UserRecord, UserRepositoryPort


class AuthenticateTelegramUserUseCase:
    """Zero-form Telegram login: upserts one STUDENT per telegram_id and preserves roles."""

    def __init__(self, users: UserRepositoryPort) -> None:
        self._users = users

    async def execute(
        self,
        *,
        telegram_id: int,
        username: str | None,
        first_name: str,
        last_name: str | None,
    ) -> UserRecord:
        tg_id = int(parse_telegram_id(telegram_id))
        clean_first = first_name.strip()
        if not clean_first:
            raise ValidationError("Telegram first_name is required.")

        user = await self._users.upsert_from_telegram(
            telegram_id=tg_id,
            username=username.strip() if username else None,
            first_name=clean_first,
            last_name=last_name.strip() if last_name else None,
        )
        if not user.is_active:
            raise AccessDeniedError("USER_DEACTIVATED", "This account has been deactivated.")
        return user


class SetUserRoleUseCase:
    def __init__(self, users: UserRepositoryPort) -> None:
        self._users = users

    async def execute(self, *, actor_role: Role, target_user_id: str, role: Role) -> None:
        if actor_role != "ADMIN":
            raise AccessDeniedError("ADMIN_ONLY", "Only administrators can change user roles.")
        await self._users.set_role(target_user_id, role)
