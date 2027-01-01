from __future__ import annotations

from typing import Any

from beraghs.shared.db.postgres_uow import PostgresUnitOfWork

from ..application.ports import LessonProgressRecord, LessonProgressRepositoryPort


def _row_to_progress(row: dict[str, Any]) -> LessonProgressRecord:
    return LessonProgressRecord(
        student_id=str(row["student_id"]),
        lesson_id=str(row["lesson_id"]),
        course_id=str(row["course_id"]),
        last_position_sec=int(row["last_position_sec"]),
        completed=bool(row["completed"]),
        last_viewed_at=row["last_viewed_at"],
    )


class PostgresLessonProgressRepository(LessonProgressRepositoryPort):
    def __init__(self, uow: PostgresUnitOfWork) -> None:
        self._uow = uow

    async def upsert(self, progress: LessonProgressRecord) -> None:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO lesson_progress (
                    student_id, lesson_id, course_id, last_position_sec, completed, last_viewed_at
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (student_id, lesson_id) DO UPDATE SET
                    last_position_sec = EXCLUDED.last_position_sec,
                    completed = EXCLUDED.completed,
                    last_viewed_at = EXCLUDED.last_viewed_at
                """,
                (
                    progress.student_id,
                    progress.lesson_id,
                    progress.course_id,
                    progress.last_position_sec,
                    progress.completed,
                    progress.last_viewed_at,
                ),
            )

    async def list_by_student_and_course(
        self, student_id: str, course_id: str
    ) -> list[LessonProgressRecord]:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                SELECT student_id, lesson_id, course_id, last_position_sec, completed, last_viewed_at
                FROM lesson_progress
                WHERE student_id = %s AND course_id = %s
                ORDER BY last_viewed_at ASC
                """,
                (student_id, course_id),
            )
            return [_row_to_progress(r) for r in await cur.fetchall()]

    async def find_last_viewed_for_course(
        self, student_id: str, course_id: str
    ) -> LessonProgressRecord | None:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                SELECT student_id, lesson_id, course_id, last_position_sec, completed, last_viewed_at
                FROM lesson_progress
                WHERE student_id = %s AND course_id = %s
                ORDER BY last_viewed_at DESC
                LIMIT 1
                """,
                (student_id, course_id),
            )
            row = await cur.fetchone()
            return _row_to_progress(row) if row else None
