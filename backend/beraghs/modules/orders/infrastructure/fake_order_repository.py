from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from typing import Literal

from beraghs.shared.fakes.fake_unit_of_work import FakeUnitOfWork
from beraghs.shared.kernel.errors import DuplicateActiveOrderError, NotFoundError
from beraghs.shared.kernel.ports import TransactionContext
from beraghs.shared.kernel.types import OrderStatus

from ..application.ports import OrderRecord, OrderRepositoryPort, PaymentReceiptRecord

_ACTIVE_STATUSES: frozenset[OrderStatus] = frozenset(
    {"PENDING_PAYMENT", "PENDING_REVIEW", "APPROVED"}
)


def _clone_order(order: OrderRecord) -> OrderRecord:
    return replace(order, receipts=[replace(r) for r in order.receipts])


class FakeOrderRepository(OrderRepositoryPort):
    def __init__(self, uow: FakeUnitOfWork | None = None) -> None:
        self._by_id: dict[str, OrderRecord] = {}
        if uow is not None:
            uow.register(self)

    def snapshot(self) -> Callable[[], None]:
        copy = {k: _clone_order(v) for k, v in self._by_id.items()}

        def _restore() -> None:
            self._by_id.clear()
            self._by_id.update(copy)

        return _restore

    async def find_by_id(
        self, order_id: str, tx: TransactionContext | None = None
    ) -> OrderRecord | None:
        found = self._by_id.get(order_id)
        return _clone_order(found) if found else None

    async def find_by_id_for_update(
        self, order_id: str, tx: TransactionContext
    ) -> OrderRecord | None:
        return await self.find_by_id(order_id, tx)

    async def find_active_for_student_and_course(
        self, student_id: str, course_id: str, tx: TransactionContext | None = None
    ) -> OrderRecord | None:
        for order in self._by_id.values():
            if (
                order.student_id == student_id
                and order.course_id == course_id
                and order.status in _ACTIVE_STATUSES
            ):
                return _clone_order(order)
        return None

    async def list_by_student(self, student_id: str) -> list[OrderRecord]:
        items = [o for o in self._by_id.values() if o.student_id == student_id]
        items.sort(key=lambda o: o.created_at, reverse=True)
        return [_clone_order(o) for o in items]

    async def list_by_status(self, status: OrderStatus) -> list[OrderRecord]:
        items = [o for o in self._by_id.values() if o.status == status]
        items.sort(key=lambda o: o.created_at)
        return [_clone_order(o) for o in items]

    async def save(self, order: OrderRecord, tx: TransactionContext | None = None) -> None:
        if order.status in _ACTIVE_STATUSES:
            for existing in self._by_id.values():
                if (
                    existing.id != order.id
                    and existing.student_id == order.student_id
                    and existing.course_id == order.course_id
                    and existing.status in _ACTIVE_STATUSES
                ):
                    raise DuplicateActiveOrderError(order.student_id, order.course_id, existing.id)
        self._by_id[order.id] = _clone_order(order)

    async def append_receipt(
        self, receipt: PaymentReceiptRecord, tx: TransactionContext | None = None
    ) -> None:
        order = self._by_id.get(receipt.order_id)
        if order is None:
            raise NotFoundError("Order", receipt.order_id)
        order.receipts.append(replace(receipt))

    async def update_receipt_status(
        self,
        *,
        receipt_id: str,
        status: Literal["APPROVED", "REJECTED"],
        rejection_reason: str | None,
        reviewed_by: str,
        reviewed_at: datetime,
        tx: TransactionContext,
    ) -> None:
        for order in self._by_id.values():
            for receipt in order.receipts:
                if receipt.id == receipt_id:
                    receipt.status = status
                    receipt.rejection_reason = rejection_reason
                    receipt.reviewed_by = reviewed_by
                    receipt.reviewed_at = reviewed_at
                    return
        raise NotFoundError("PaymentReceipt", receipt_id)
