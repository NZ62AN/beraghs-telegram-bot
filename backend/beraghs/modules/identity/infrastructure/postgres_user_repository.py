from __future__ import annotations

from typing import Any

from beraghs.shared.db.postgres_uow import PostgresUnitOfWork
from beraghs.shared.kernel.types import Role

from ..application.ports import UserRecord, UserRepositoryPort


def _row_to_user(row: dict[str, Any]) -> UserRecord:
    return UserRecord(
        id=str(row["id"]),
        telegram_id=int(row["telegram_id"]),
        username=row["username"],
        first_name=str(row["first_name"]),
        last_name=row["last_name"],
        role=row["role"],
        is_active=bool(row["is_active"]),
    )


class PostgresUserRepository(UserRepositoryPort):
    def __init__(self, uow: PostgresUnitOfWork) -> None:
        self._uow = uow

    async def find_by_id(self, user_id: str) -> UserRecord | None:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                "SELECT id, telegram_id, username, first_name, last_name, role, is_active "
                "FROM users WHERE id = %s",
                (user_id,),
            )
            row = await cur.fetchone()
            return _row_to_user(row) if row else None

    async def find_by_telegram_id(self, telegram_id: int) -> UserRecord | None:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                "SELECT id, telegram_id, username, first_name, last_name, role, is_active "
                "FROM users WHERE telegram_id = %s",
                (telegram_id,),
            )
            row = await cur.fetchone()
            return _row_to_user(row) if row else None

    async def upsert_from_telegram(
        self,
        *,
        telegram_id: int,
        username: str | None,
        first_name: str,
        last_name: str | None,
    ) -> UserRecord:
        import uuid

        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO users (id, telegram_id, username, first_name, last_name, role, is_active)
                VALUES (%s, %s, %s, %s, %s, 'STUDENT', TRUE)
                ON CONFLICT (telegram_id) DO UPDATE SET
                    username = EXCLUDED.username,
                    first_name = EXCLUDED.first_name,
                    last_name = EXCLUDED.last_name,
                    updated_at = NOW()
                RETURNING id, telegram_id, username, first_name, last_name, role, is_active
                """,
                (str(uuid.uuid4()), telegram_id, username, first_name, last_name),
            )
            row = await cur.fetchone()
            return _row_to_user(row)

    async def set_role(self, user_id: str, role: Role) -> None:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                "UPDATE users SET role = %s, updated_at = NOW() WHERE id = %s",
                (role, user_id),
            )

    async def set_active(self, user_id: str, is_active: bool) -> None:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                "UPDATE users SET is_active = %s, updated_at = NOW() WHERE id = %s",
                (is_active, user_id),
            )
