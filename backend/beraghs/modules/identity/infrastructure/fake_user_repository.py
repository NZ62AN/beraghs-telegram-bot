from __future__ import annotations

from dataclasses import replace

from beraghs.shared.kernel.errors import NotFoundError
from beraghs.shared.kernel.ports import IdGeneratorPort
from beraghs.shared.kernel.types import Role

from ..application.ports import UserRecord, UserRepositoryPort


class FakeUserRepository(UserRepositoryPort):
    def __init__(self, ids: IdGeneratorPort) -> None:
        self._ids = ids
        self._by_id: dict[str, UserRecord] = {}
        self._id_by_tg: dict[int, str] = {}

    async def find_by_id(self, user_id: str) -> UserRecord | None:
        found = self._by_id.get(user_id)
        return replace(found) if found else None

    async def find_by_telegram_id(self, telegram_id: int) -> UserRecord | None:
        user_id = self._id_by_tg.get(telegram_id)
        return await self.find_by_id(user_id) if user_id else None

    async def upsert_from_telegram(
        self,
        *,
        telegram_id: int,
        username: str | None,
        first_name: str,
        last_name: str | None,
    ) -> UserRecord:
        existing_id = self._id_by_tg.get(telegram_id)
        if existing_id is not None:
            existing = self._by_id[existing_id]
            updated = replace(
                existing,
                username=username,
                first_name=first_name,
                last_name=last_name,
                # Never overwrite role on repeat Telegram login
            )
            self._by_id[existing_id] = updated
            return replace(updated)

        created = UserRecord(
            id=self._ids.next_uuid(),
            telegram_id=telegram_id,
            username=username,
            first_name=first_name,
            last_name=last_name,
            role="STUDENT",
            is_active=True,
        )
        self._by_id[created.id] = created
        self._id_by_tg[telegram_id] = created.id
        return replace(created)

    async def set_role(self, user_id: str, role: Role) -> None:
        existing = self._by_id.get(user_id)
        if existing is None:
            raise NotFoundError("User", user_id)
        self._by_id[user_id] = replace(existing, role=role)

    async def set_active(self, user_id: str, is_active: bool) -> None:
        existing = self._by_id.get(user_id)
        if existing is None:
            raise NotFoundError("User", user_id)
        self._by_id[user_id] = replace(existing, is_active=is_active)
