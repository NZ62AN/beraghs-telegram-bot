from __future__ import annotations

from dataclasses import replace

from beraghs.modules.catalog.application.ports import CatalogRepositoryPort
from beraghs.modules.enrollments.application.ports import EnrollmentRepositoryPort
from beraghs.modules.notifications.application.ports import NotificationOutboxPort
from beraghs.modules.settings.application.ports import SettingsRepositoryPort
from beraghs.shared.kernel.errors import (
    AccessDeniedError,
    DuplicateActiveOrderError,
    InvalidOrderTransitionError,
    NotFoundError,
    ValidationError,
)
from beraghs.shared.kernel.ports import (
    ClockPort,
    IdGeneratorPort,
    TransactionContext,
    UnitOfWorkPort,
)
from beraghs.shared.kernel.types import Role

from .ports import OrderRecord, OrderRepositoryPort, PaymentReceiptRecord


class CreateOrderUseCase:
    """Creates a PENDING_PAYMENT order snapshotting integer IRR price and current bank card."""

    def __init__(
        self,
        *,
        orders: OrderRepositoryPort,
        catalog: CatalogRepositoryPort,
        settings: SettingsRepositoryPort,
        clock: ClockPort,
        ids: IdGeneratorPort,
    ) -> None:
        self._orders = orders
        self._catalog = catalog
        self._settings = settings
        self._clock = clock
        self._ids = ids

    async def execute(
        self,
        *,
        student_id: str,
        course_id: str,
        jalali_year: int,
        sequence: int,
    ) -> OrderRecord:
        course = await self._catalog.get_course_by_id(course_id)
        if course is None or course.status != "PUBLISHED":
            raise NotFoundError("PublishedCourse", course_id)

        existing = await self._orders.find_active_for_student_and_course(student_id, course_id)
        if existing is not None:
            raise DuplicateActiveOrderError(student_id, course_id, existing.id)

        card_snapshot = await self._settings.get_bank_card_settings()
        now = self._clock.now()
        order = OrderRecord(
            id=self._ids.next_uuid(),
            order_number=self._ids.next_order_number(jalali_year, sequence),
            student_id=student_id,
            course_id=course_id,
            amount_snapshot=course.price,
            card_snapshot=card_snapshot,
            status="PENDING_PAYMENT",
            created_at=now,
            updated_at=now,
            receipts=[],
        )
        await self._orders.save(order)
        return order


class AttachReceiptUseCase:
    """Appends an immutable payment receipt attempt and transitions order to PENDING_REVIEW."""

    def __init__(
        self,
        *,
        orders: OrderRepositoryPort,
        outbox: NotificationOutboxPort,
        clock: ClockPort,
        ids: IdGeneratorPort,
    ) -> None:
        self._orders = orders
        self._outbox = outbox
        self._clock = clock
        self._ids = ids

    async def execute(
        self,
        *,
        order_id: str,
        student_id: str,
        telegram_file_id: str,
        student_note: str | None,
    ) -> PaymentReceiptRecord:
        order = await self._orders.find_by_id(order_id)
        if order is None:
            raise NotFoundError("Order", order_id)
        if order.student_id != student_id:
            raise AccessDeniedError("NOT_ORDER_OWNER", "You cannot upload receipts for another student's order.")
        if order.status not in ("PENDING_PAYMENT", "REJECTED"):
            raise InvalidOrderTransitionError(order.id, order.status, "ATTACH_RECEIPT")

        file_id = telegram_file_id.strip()
        if not file_id:
            raise ValidationError("Receipt telegram_file_id is required.")

        now = self._clock.now()
        receipt = PaymentReceiptRecord(
            id=self._ids.next_uuid(),
            order_id=order.id,
            attempt_no=len(order.receipts) + 1,
            telegram_file_id=file_id,
            student_note=student_note.strip() if student_note else None,
            status="PENDING",
            rejection_reason=None,
            reviewed_by=None,
            reviewed_at=None,
            created_at=now,
        )
        updated_order = replace(order, status="PENDING_REVIEW", updated_at=now)
        await self._orders.append_receipt(receipt)
        await self._orders.save(updated_order)
        await self._outbox.enqueue(
            event_id=self._ids.next_uuid(),
            event_type="RECEIPT_RECEIVED",
            recipient_user_id=student_id,
            payload_json={"order_id": order.id, "order_number": order.order_number, "attempt_no": receipt.attempt_no},
            created_at=now,
        )
        return receipt


class RejectOrderUseCase:
    """Atomically rejects the latest pending receipt with a mandatory reason."""

    def __init__(
        self,
        *,
        orders: OrderRepositoryPort,
        outbox: NotificationOutboxPort,
        uow: UnitOfWorkPort,
        clock: ClockPort,
        ids: IdGeneratorPort,
    ) -> None:
        self._orders = orders
        self._outbox = outbox
        self._uow = uow
        self._clock = clock
        self._ids = ids

    async def execute(
        self,
        *,
        actor_role: Role,
        actor_user_id: str,
        order_id: str,
        reason: str,
    ) -> None:
        if actor_role != "ADMIN":
            raise AccessDeniedError("ADMIN_ONLY", "Only administrators can reject orders.")
        clean_reason = reason.strip()
        if not clean_reason:
            raise ValidationError("A rejection reason is required.")

        now = self._clock.now()
        event_id = self._ids.next_uuid()

        async def _tx_work(tx: TransactionContext) -> None:
            order = await self._orders.find_by_id_for_update(order_id, tx)
            if order is None:
                raise NotFoundError("Order", order_id)
            if order.status != "PENDING_REVIEW":
                raise InvalidOrderTransitionError(order.id, order.status, "REJECT")

            pending_receipts = [r for r in order.receipts if r.status == "PENDING"]
            if pending_receipts:
                latest = pending_receipts[-1]
                await self._orders.update_receipt_status(
                    receipt_id=latest.id,
                    status="REJECTED",
                    rejection_reason=clean_reason,
                    reviewed_by=actor_user_id,
                    reviewed_at=now,
                    tx=tx,
                )
            await self._orders.save(replace(order, status="REJECTED", updated_at=now), tx)
            await self._outbox.enqueue(
                event_id=event_id,
                event_type="PAYMENT_REJECTED",
                recipient_user_id=order.student_id,
                payload_json={
                    "order_id": order.id,
                    "order_number": order.order_number,
                    "reason": clean_reason,
                },
                created_at=now,
                tx=tx,
            )

        await self._uow.run(_tx_work)


class ApproveOrderUseCase:
    """Atomically approves an order, grants permanent enrollment, and enqueues notification."""

    def __init__(
        self,
        *,
        orders: OrderRepositoryPort,
        enrollments: EnrollmentRepositoryPort,
        outbox: NotificationOutboxPort,
        uow: UnitOfWorkPort,
        clock: ClockPort,
        ids: IdGeneratorPort,
    ) -> None:
        self._orders = orders
        self._enrollments = enrollments
        self._outbox = outbox
        self._uow = uow
        self._clock = clock
        self._ids = ids

    async def execute(
        self,
        *,
        actor_role: Role,
        actor_user_id: str,
        order_id: str,
    ) -> None:
        if actor_role != "ADMIN":
            raise AccessDeniedError("ADMIN_ONLY", "Only administrators can approve orders.")

        now = self._clock.now()
        enrollment_id = self._ids.next_uuid()
        event_id = self._ids.next_uuid()

        async def _tx_work(tx: TransactionContext) -> None:
            order = await self._orders.find_by_id_for_update(order_id, tx)
            if order is None:
                raise NotFoundError("Order", order_id)
            if order.status != "PENDING_REVIEW":
                raise InvalidOrderTransitionError(order.id, order.status, "APPROVE")

            pending_receipts = [r for r in order.receipts if r.status == "PENDING"]
            if pending_receipts:
                latest = pending_receipts[-1]
                await self._orders.update_receipt_status(
                    receipt_id=latest.id,
                    status="APPROVED",
                    rejection_reason=None,
                    reviewed_by=actor_user_id,
                    reviewed_at=now,
                    tx=tx,
                )
            await self._orders.save(replace(order, status="APPROVED", updated_at=now), tx)
            await self._enrollments.grant_or_reactivate(
                enrollment_id=enrollment_id,
                student_id=order.student_id,
                course_id=order.course_id,
                order_id=order.id,
                granted_at=now,
                tx=tx,
            )
            await self._outbox.enqueue(
                event_id=event_id,
                event_type="PAYMENT_APPROVED",
                recipient_user_id=order.student_id,
                payload_json={
                    "order_id": order.id,
                    "order_number": order.order_number,
                    "course_id": order.course_id,
                },
                created_at=now,
                tx=tx,
            )

        await self._uow.run(_tx_work)
