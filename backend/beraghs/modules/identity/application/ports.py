from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from beraghs.shared.kernel.types import Role


@dataclass(slots=True)
class UserRecord:
    id: str
    telegram_id: int
    username: str | None
    first_name: str
    last_name: str | None
    role: Role
    is_active: bool


class UserRepositoryPort(Protocol):
    async def find_by_id(self, user_id: str) -> UserRecord | None: ...
    async def find_by_telegram_id(self, telegram_id: int) -> UserRecord | None: ...
    async def upsert_from_telegram(
        self,
        *,
        telegram_id: int,
        username: str | None,
        first_name: str,
        last_name: str | None,
    ) -> UserRecord:
        """Always defaults a new user to STUDENT; never overwrites an existing role."""
        ...
    async def set_role(self, user_id: str, role: Role) -> None: ...
    async def set_active(self, user_id: str, is_active: bool) -> None: ...
