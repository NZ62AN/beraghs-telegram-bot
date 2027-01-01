from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol, TypeVar

T = TypeVar("T")


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class IdGeneratorPort(Protocol):
    def next_uuid(self) -> str: ...
    def next_order_number(self, jalali_year: int, sequence: int) -> str: ...


@dataclass(frozen=True, slots=True)
class TransactionContext:
    token: Any


class UnitOfWorkPort(Protocol):
    async def run(self, work: Callable[[TransactionContext], Awaitable[T]]) -> T: ...
