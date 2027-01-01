from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from beraghs.shared.kernel.ports import TransactionContext
from beraghs.shared.kernel.types import EnrollmentStatus


@dataclass(slots=True)
class EnrollmentRecord:
    id: str
    student_id: str
    course_id: str
    order_id: str
    status: EnrollmentStatus
    granted_at: datetime
    revoked_at: datetime | None
    revoke_reason: str | None


class EnrollmentRepositoryPort(Protocol):
    async def find_by_student_and_course(
        self, student_id: str, course_id: str, tx: TransactionContext | None = None
    ) -> EnrollmentRecord | None: ...
    async def list_active_by_student(self, student_id: str) -> list[EnrollmentRecord]: ...
    async def grant_or_reactivate(
        self,
        *,
        enrollment_id: str,
        student_id: str,
        course_id: str,
        order_id: str,
        granted_at: datetime,
        tx: TransactionContext,
    ) -> EnrollmentRecord: ...
    async def revoke(
        self,
        *,
        student_id: str,
        course_id: str,
        revoked_at: datetime,
        reason: str,
        tx: TransactionContext,
    ) -> None: ...
