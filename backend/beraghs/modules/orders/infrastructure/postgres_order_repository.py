from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from beraghs.shared.db.postgres_uow import PostgresUnitOfWork
from beraghs.shared.kernel.errors import DuplicateActiveOrderError
from beraghs.shared.kernel.money import create_money
from beraghs.shared.kernel.ports import TransactionContext
from beraghs.shared.kernel.types import BankCardSnapshot, OrderStatus

from ..application.ports import OrderRecord, OrderRepositoryPort, PaymentReceiptRecord


def _row_to_receipt(row: dict[str, Any]) -> PaymentReceiptRecord:
    return PaymentReceiptRecord(
        id=str(row["id"]),
        order_id=str(row["order_id"]),
        attempt_no=int(row["attempt_no"]),
        telegram_file_id=str(row["telegram_file_id"]),
        student_note=row["student_note"],
        status=row["status"],
        rejection_reason=row["rejection_reason"],
        reviewed_by=str(row["reviewed_by"]) if row["reviewed_by"] else None,
        reviewed_at=row["reviewed_at"],
        created_at=row["created_at"],
    )


def _row_to_order(row: dict[str, Any], receipts: list[PaymentReceiptRecord]) -> OrderRecord:
    return OrderRecord(
        id=str(row["id"]),
        order_number=str(row["order_number"]),
        student_id=str(row["student_id"]),
        course_id=str(row["course_id"]),
        amount_snapshot=create_money(int(row["amount_irr"])),
        card_snapshot=BankCardSnapshot(
            card_number=str(row["card_number_snap"]),
            card_holder=str(row["card_holder_snap"]),
            payment_note=str(row["payment_note_snap"]),
        ),
        status=row["status"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        receipts=receipts,
    )


class PostgresOrderRepository(OrderRepositoryPort):
    def __init__(self, uow: PostgresUnitOfWork) -> None:
        self._uow = uow

    async def _fetch_receipts(self, conn: Any, order_id: str) -> list[PaymentReceiptRecord]:
        async with conn.cursor() as cur:
            await cur.execute(
                """
                SELECT id, order_id, attempt_no, telegram_file_id, student_note,
                       status, rejection_reason, reviewed_by, reviewed_at, created_at
                FROM payment_receipts
                WHERE order_id = %s
                ORDER BY attempt_no ASC
                """,
                (order_id,),
            )
            return [_row_to_receipt(r) for r in await cur.fetchall()]

    async def _find(self, order_id: str, tx: TransactionContext | None, for_update: bool) -> OrderRecord | None:
        lock = " FOR UPDATE" if for_update else ""
        sql = (
            "SELECT id, order_number, student_id, course_id, amount_irr, currency, "
            "card_number_snap, card_holder_snap, payment_note_snap, status, created_at, updated_at "
            f"FROM orders WHERE id = %s{lock}"
        )

        async def _query(conn: Any) -> OrderRecord | None:
            async with conn.cursor() as cur:
                await cur.execute(sql, (order_id,))
                row = await cur.fetchone()
                if row is None:
                    return None
                receipts = await self._fetch_receipts(conn, str(row["id"]))
                return _row_to_order(row, receipts)

        if tx is not None:
            return await _query(tx.token)
        async with await self._uow.open_connection() as conn:
            return await _query(conn)

    async def find_by_id(self, order_id: str, tx: TransactionContext | None = None) -> OrderRecord | None:
        return await self._find(order_id, tx, for_update=False)

    async def find_by_id_for_update(self, order_id: str, tx: TransactionContext) -> OrderRecord | None:
        return await self._find(order_id, tx, for_update=True)

    async def find_active_for_student_and_course(
        self, student_id: str, course_id: str, tx: TransactionContext | None = None
    ) -> OrderRecord | None:
        sql = (
            "SELECT id, order_number, student_id, course_id, amount_irr, currency, "
            "card_number_snap, card_holder_snap, payment_note_snap, status, created_at, updated_at "
            "FROM orders WHERE student_id = %s AND course_id = %s "
            "AND status IN ('PENDING_PAYMENT', 'PENDING_REVIEW', 'APPROVED') LIMIT 1"
        )

        async def _query(conn: Any) -> OrderRecord | None:
            async with conn.cursor() as cur:
                await cur.execute(sql, (student_id, course_id))
                row = await cur.fetchone()
                if row is None:
                    return None
                return _row_to_order(row, await self._fetch_receipts(conn, str(row["id"])))

        if tx is not None:
            return await _query(tx.token)
        async with await self._uow.open_connection() as conn:
            return await _query(conn)

    async def list_by_student(self, student_id: str) -> list[OrderRecord]:
        async with await self._uow.open_connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT id, order_number, student_id, course_id, amount_irr, currency, "
                    "card_number_snap, card_holder_snap, payment_note_snap, status, created_at, updated_at "
                    "FROM orders WHERE student_id = %s ORDER BY created_at DESC",
                    (student_id,),
                )
                rows = await cur.fetchall()
            return [_row_to_order(r, await self._fetch_receipts(conn, str(r["id"]))) for r in rows]

    async def list_by_status(self, status: OrderStatus) -> list[OrderRecord]:
        async with await self._uow.open_connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT id, order_number, student_id, course_id, amount_irr, currency, "
                    "card_number_snap, card_holder_snap, payment_note_snap, status, created_at, updated_at "
                    "FROM orders WHERE status = %s ORDER BY created_at ASC",
                    (status,),
                )
                rows = await cur.fetchall()
            return [_row_to_order(r, await self._fetch_receipts(conn, str(r["id"]))) for r in rows]

    async def save(self, order: OrderRecord, tx: TransactionContext | None = None) -> None:
        sql = """
            INSERT INTO orders (
                id, order_number, student_id, course_id, amount_irr, currency,
                card_number_snap, card_holder_snap, payment_note_snap, status, created_at, updated_at
            )
            VALUES (%s, %s, %s, %s, %s, 'IRR', %s, %s, %s, %s, %s, %s)
            ON CONFLICT (id) DO UPDATE SET
                status = EXCLUDED.status,
                updated_at = EXCLUDED.updated_at
        """
        params = (
            order.id,
            order.order_number,
            order.student_id,
            order.course_id,
            order.amount_snapshot.amount,
            order.card_snapshot.card_number,
            order.card_snapshot.card_holder,
            order.card_snapshot.payment_note,
            order.status,
            order.created_at,
            order.updated_at,
        )

        async def _exec(conn: Any) -> None:
            try:
                async with conn.cursor() as cur:
                    await cur.execute(sql, params)
            except Exception as exc:  # translate unique partial index error
                if "uniq_active_order_per_student_course" in str(exc):
                    raise DuplicateActiveOrderError(order.student_id, order.course_id, "existing") from exc
                raise

        if tx is not None:
            await _exec(tx.token)
            return
        async with await self._uow.open_connection() as conn:
            await _exec(conn)

    async def append_receipt(
        self, receipt: PaymentReceiptRecord, tx: TransactionContext | None = None
    ) -> None:
        sql = """
            INSERT INTO payment_receipts (
                id, order_id, attempt_no, telegram_file_id, student_note,
                status, rejection_reason, reviewed_by, reviewed_at, created_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        params = (
            receipt.id,
            receipt.order_id,
            receipt.attempt_no,
            receipt.telegram_file_id,
            receipt.student_note,
            receipt.status,
            receipt.rejection_reason,
            receipt.reviewed_by,
            receipt.reviewed_at,
            receipt.created_at,
        )

        async def _exec(conn: Any) -> None:
            async with conn.cursor() as cur:
                await cur.execute(sql, params)

        if tx is not None:
            await _exec(tx.token)
            return
        async with await self._uow.open_connection() as conn:
            await _exec(conn)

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
        conn: Any = tx.token
        async with conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE payment_receipts
                SET status = %s, rejection_reason = %s, reviewed_by = %s, reviewed_at = %s
                WHERE id = %s
                """,
                (status, rejection_reason, reviewed_by, reviewed_at, receipt_id),
            )
