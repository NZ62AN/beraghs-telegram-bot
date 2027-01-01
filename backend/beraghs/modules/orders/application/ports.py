from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, Protocol

from beraghs.shared.kernel.money import Money
from beraghs.shared.kernel.ports import TransactionContext
from beraghs.shared.kernel.types import BankCardSnapshot, OrderStatus, ReceiptStatus


@dataclass(slots=True)
class PaymentReceiptRecord:
    id: str
    order_id: str
    attempt_no: int
    telegram_file_id: str
    student_note: str | None
    status: ReceiptStatus
    rejection_reason: str | None
    reviewed_by: str | None
    reviewed_at: datetime | None
    created_at: datetime


@dataclass(slots=True)
class OrderRecord:
    id: str
    order_number: str
    student_id: str
    course_id: str
    amount_snapshot: Money
    card_snapshot: BankCardSnapshot
    status: OrderStatus
    created_at: datetime
    updated_at: datetime
    receipts: list[PaymentReceiptRecord] = field(default_factory=list)


class OrderRepositoryPort(Protocol):
    async def find_by_id(self, order_id: str, tx: TransactionContext | None = None) -> OrderRecord | None: ...
    async def find_by_id_for_update(self, order_id: str, tx: TransactionContext) -> OrderRecord | None: ...
    async def find_active_for_student_and_course(
        self, student_id: str, course_id: str, tx: TransactionContext | None = None
    ) -> OrderRecord | None:
        """Matches active statuses: PENDING_PAYMENT | PENDING_REVIEW | APPROVED."""
        ...
    async def list_by_student(self, student_id: str) -> list[OrderRecord]: ...
    async def list_by_status(self, status: OrderStatus) -> list[OrderRecord]: ...
    async def save(self, order: OrderRecord, tx: TransactionContext | None = None) -> None: ...
    async def append_receipt(
        self, receipt: PaymentReceiptRecord, tx: TransactionContext | None = None
    ) -> None: ...
    async def update_receipt_status(
        self,
        *,
        receipt_id: str,
        status: Literal["APPROVED", "REJECTED"],
        rejection_reason: str | None,
        reviewed_by: str,
        reviewed_at: datetime,
        tx: TransactionContext,
    ) -> None: ...
