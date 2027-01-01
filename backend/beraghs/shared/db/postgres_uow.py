from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from beraghs.shared.kernel.ports import TransactionContext, UnitOfWorkPort

T = TypeVar("T")


class PostgresUnitOfWork(UnitOfWorkPort):
    """psycopg v3 async UnitOfWork for Neon / PostgreSQL 16 (minimal cold-start footprint)."""

    def __init__(self, database_url: str) -> None:
        self._database_url = database_url

    async def open_connection(self) -> Any:
        import psycopg
        from psycopg.rows import dict_row

        return await psycopg.AsyncConnection.connect(
            self._database_url,
            row_factory=dict_row,
            autocommit=True,
        )

    async def run(self, work: Callable[[TransactionContext], Awaitable[T]]) -> T:
        import psycopg
        from psycopg.rows import dict_row

        async with await psycopg.AsyncConnection.connect(
            self._database_url,
            row_factory=dict_row,
            autocommit=False,
        ) as conn, conn.transaction():
            return await work(TransactionContext(token=conn))
