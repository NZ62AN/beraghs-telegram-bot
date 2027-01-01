from __future__ import annotations

from beraghs.modules.notifications.application.ports import NotificationOutboxPort
from beraghs.shared.kernel.errors import AccessDeniedError, ValidationError
from beraghs.shared.kernel.ports import (
    ClockPort,
    IdGeneratorPort,
    TransactionContext,
    UnitOfWorkPort,
)
from beraghs.shared.kernel.types import Role

from .ports import EnrollmentRecord, EnrollmentRepositoryPort


class HasActiveEnrollmentUseCase:
    """Checks permanent course-scoped ownership (no expiration)."""

    def __init__(self, enrollments: EnrollmentRepositoryPort) -> None:
        self._enrollments = enrollments

    async def execute(self, student_id: str, course_id: str) -> bool:
        record = await self._enrollments.find_by_student_and_course(student_id, course_id)
        return record is not None and record.status == "ACTIVE"


class ListMyCoursesUseCase:
    def __init__(self, enrollments: EnrollmentRepositoryPort) -> None:
        self._enrollments = enrollments

    async def execute(self, student_id: str) -> list[EnrollmentRecord]:
        return await self._enrollments.list_active_by_student(student_id)


class RevokeEnrollmentUseCase:
    """Atomically revokes course access with a mandatory reason and enqueues notification."""

    def __init__(
        self,
        *,
        enrollments: EnrollmentRepositoryPort,
        outbox: NotificationOutboxPort,
        uow: UnitOfWorkPort,
        clock: ClockPort,
        ids: IdGeneratorPort,
    ) -> None:
        self._enrollments = enrollments
        self._outbox = outbox
        self._uow = uow
        self._clock = clock
        self._ids = ids

    async def execute(
        self,
        *,
        actor_role: Role,
        student_id: str,
        course_id: str,
        reason: str,
    ) -> None:
        if actor_role != "ADMIN":
            raise AccessDeniedError("ADMIN_ONLY", "Only administrators can revoke course access.")
        clean_reason = reason.strip()
        if not clean_reason:
            raise ValidationError("A revocation reason is required.")

        now = self._clock.now()
        event_id = self._ids.next_uuid()

        async def _tx_work(tx: TransactionContext) -> None:
            await self._enrollments.revoke(
                student_id=student_id,
                course_id=course_id,
                revoked_at=now,
                reason=clean_reason,
                tx=tx,
            )
            await self._outbox.enqueue(
                event_id=event_id,
                event_type="ACCESS_REVOKED",
                recipient_user_id=student_id,
                payload_json={"course_id": course_id, "reason": clean_reason},
                created_at=now,
                tx=tx,
            )

        await self._uow.run(_tx_work)
