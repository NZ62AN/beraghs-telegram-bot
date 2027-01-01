from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Protocol, TypeVar

from ..kernel.ports import TransactionContext, UnitOfWorkPort

T = TypeVar("T")


class RollbackHook(Protocol):
    def snapshot(self) -> Callable[[], None]: ...


class FakeUnitOfWork(UnitOfWorkPort):
    """In-memory UnitOfWork that restores registered fake snapshots on exception."""

    def __init__(self) -> None:
        self._tx_sequence = 0
        self._depth = 0
        self._hooks: list[RollbackHook] = []
        self.committed_count = 0
        self.rolled_back_count = 0

    def register(self, hook: RollbackHook) -> None:
        self._hooks.append(hook)

    async def run(self, work: Callable[[TransactionContext], Awaitable[T]]) -> T:
        is_outermost = self._depth == 0
        restores = [hook.snapshot() for hook in self._hooks] if is_outermost else []
        self._tx_sequence += 1
        self._depth += 1
        tx = TransactionContext(token=f"fake-tx-{self._tx_sequence}")

        try:
            result = await work(tx)
            if is_outermost:
                self.committed_count += 1
            return result
        except Exception:
            if is_outermost:
                for restore in reversed(restores):
                    restore()
                self.rolled_back_count += 1
            raise
        finally:
            self._depth -= 1
