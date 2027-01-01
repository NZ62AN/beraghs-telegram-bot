from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime

from beraghs.shared.fakes.fake_unit_of_work import FakeUnitOfWork
from beraghs.shared.kernel.errors import NotFoundError
from beraghs.shared.kernel.ports import TransactionContext

from ..application.ports import EnrollmentRecord, EnrollmentRepositoryPort


def _key(student_id: str, course_id: str) -> tuple[str, str]:
    return (student_id, course_id)


class FakeEnrollmentRepository(EnrollmentRepositoryPort):
    def __init__(self, uow: FakeUnitOfWork | None = None) -> None:
        self._store: dict[tuple[str, str], EnrollmentRecord] = {}
        if uow is not None:
            uow.register(self)

    def snapshot(self) -> Callable[[], None]:
        copy = {k: replace(v) for k, v in self._store.items()}

        def _restore() -> None:
            self._store.clear()
            self._store.update(copy)

        return _restore

    async def find_by_student_and_course(
        self, student_id: str, course_id: str, tx: TransactionContext | None = None
    ) -> EnrollmentRecord | None:
        found = self._store.get(_key(student_id, course_id))
        return replace(found) if found else None

    async def list_active_by_student(self, student_id: str) -> list[EnrollmentRecord]:
        return [
            replace(e)
            for e in self._store.values()
            if e.student_id == student_id and e.status == "ACTIVE"
        ]

    async def grant_or_reactivate(
        self,
        *,
        enrollment_id: str,
        student_id: str,
        course_id: str,
        order_id: str,
        granted_at: datetime,
        tx: TransactionContext,
    ) -> EnrollmentRecord:
        k = _key(student_id, course_id)
        existing = self._store.get(k)
        record = EnrollmentRecord(
            id=existing.id if existing else enrollment_id,
            student_id=student_id,
            course_id=course_id,
            order_id=order_id,
            status="ACTIVE",
            granted_at=granted_at,
            revoked_at=None,
            revoke_reason=None,
        )
        self._store[k] = record
        return replace(record)

    async def revoke(
        self,
        *,
        student_id: str,
        course_id: str,
        revoked_at: datetime,
        reason: str,
        tx: TransactionContext,
    ) -> None:
        k = _key(student_id, course_id)
        existing = self._store.get(k)
        if existing is None:
            raise NotFoundError("Enrollment", f"{student_id}::{course_id}")
        self._store[k] = replace(
            existing,
            status="REVOKED",
            revoked_at=revoked_at,
            revoke_reason=reason,
        )
