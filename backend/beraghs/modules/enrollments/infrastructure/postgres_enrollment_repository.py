from __future__ import annotations

from datetime import datetime
from typing import Any

from beraghs.shared.db.postgres_uow import PostgresUnitOfWork
from beraghs.shared.kernel.ports import TransactionContext

from ..application.ports import EnrollmentRecord, EnrollmentRepositoryPort


def _row_to_enrollment(row: dict[str, Any]) -> EnrollmentRecord:
    return EnrollmentRecord(
        id=str(row["id"]),
        student_id=str(row["student_id"]),
        course_id=str(row["course_id"]),
        order_id=str(row["order_id"]),
        status=row["status"],
        granted_at=row["granted_at"],
        revoked_at=row["revoked_at"],
        revoke_reason=row["revoke_reason"],
    )


class PostgresEnrollmentRepository(EnrollmentRepositoryPort):
    def __init__(self, uow: PostgresUnitOfWork) -> None:
        self._uow = uow

    async def find_by_student_and_course(
        self, student_id: str, course_id: str, tx: TransactionContext | None = None
    ) -> EnrollmentRecord | None:
        sql = (
            "SELECT id, student_id, course_id, order_id, status, granted_at, revoked_at, revoke_reason "
            "FROM enrollments WHERE student_id = %s AND course_id = %s"
        )

        async def _query(conn: Any) -> EnrollmentRecord | None:
            async with conn.cursor() as cur:
                await cur.execute(sql, (student_id, course_id))
                row = await cur.fetchone()
                return _row_to_enrollment(row) if row else None

        if tx is not None:
            return await _query(tx.token)
        async with await self._uow.open_connection() as conn:
            return await _query(conn)

    async def list_active_by_student(self, student_id: str) -> list[EnrollmentRecord]:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                "SELECT id, student_id, course_id, order_id, status, granted_at, revoked_at, revoke_reason "
                "FROM enrollments WHERE student_id = %s AND status = 'ACTIVE'",
                (student_id,),
            )
            return [_row_to_enrollment(r) for r in await cur.fetchall()]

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
        conn: Any = tx.token
        async with conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO enrollments (id, student_id, course_id, order_id, status, granted_at)
                VALUES (%s, %s, %s, %s, 'ACTIVE', %s)
                ON CONFLICT (student_id, course_id) DO UPDATE SET
                    order_id = EXCLUDED.order_id,
                    status = 'ACTIVE',
                    granted_at = EXCLUDED.granted_at,
                    revoked_at = NULL,
                    revoke_reason = NULL
                RETURNING id, student_id, course_id, order_id, status, granted_at, revoked_at, revoke_reason
                """,
                (enrollment_id, student_id, course_id, order_id, granted_at),
            )
            return _row_to_enrollment(await cur.fetchone())

    async def revoke(
        self,
        *,
        student_id: str,
        course_id: str,
        revoked_at: datetime,
        reason: str,
        tx: TransactionContext,
    ) -> None:
        conn: Any = tx.token
        async with conn.cursor() as cur:
            await cur.execute(
                """
                UPDATE enrollments
                SET status = 'REVOKED', revoked_at = %s, revoke_reason = %s
                WHERE student_id = %s AND course_id = %s
                """,
                (revoked_at, reason, student_id, course_id),
            )
