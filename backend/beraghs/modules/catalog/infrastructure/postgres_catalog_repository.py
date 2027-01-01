from __future__ import annotations

from typing import Any

from beraghs.shared.db.postgres_uow import PostgresUnitOfWork
from beraghs.shared.kernel.money import create_money
from beraghs.shared.kernel.types import CourseStatus, LessonVisibility

from ..application.ports import (
    CatalogRepositoryPort,
    CourseSummary,
    DanceStyleSummary,
    InstructorSummary,
    LessonAssetRecord,
    LessonRecord,
)


def _row_to_course(row: dict[str, Any]) -> CourseSummary:
    return CourseSummary(
        id=str(row["id"]),
        style_id=str(row["style_id"]),
        instructor_id=str(row["instructor_id"]),
        title_en=str(row["title_en"]),
        title_fa=str(row["title_fa"]),
        description_fa=row["description_fa"],
        level=row["level"],
        price=create_money(int(row["price_irr"])),
        status=row["status"],
        chapter_count=int(row["chapter_count"]),
        visible_lesson_count=int(row["visible_lesson_count"]),
    )


class PostgresCatalogRepository(CatalogRepositoryPort):
    def __init__(self, uow: PostgresUnitOfWork) -> None:
        self._uow = uow

    async def list_active_styles_with_published_courses(self) -> list[DanceStyleSummary]:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                SELECT DISTINCT ds.id, ds.title_en, ds.title_fa, ds.description_fa,
                                ds.cover_file_id, ds.sort_order
                FROM dance_styles ds
                JOIN courses c ON c.style_id = ds.id AND c.status = 'PUBLISHED'
                WHERE ds.is_active = TRUE
                ORDER BY ds.sort_order ASC, ds.title_en ASC
                """
            )
            rows = await cur.fetchall()
            return [
                DanceStyleSummary(
                    id=str(r["id"]),
                    title_en=str(r["title_en"]),
                    title_fa=str(r["title_fa"]),
                    description_fa=r["description_fa"],
                    cover_file_id=r["cover_file_id"],
                    sort_order=int(r["sort_order"]),
                )
                for r in rows
            ]

    async def list_instructors_for_style(
        self, style_id: str, page: int, limit: int
    ) -> list[InstructorSummary]:
        offset = max(0, (page - 1) * limit)
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                SELECT i.id, i.name_en, i.name_fa, i.bio_fa, i.avatar_file_id, i.sort_order,
                       COUNT(c.id)::int AS published_course_count
                FROM instructors i
                JOIN courses c ON c.instructor_id = i.id
                              AND c.style_id = %s
                              AND c.status = 'PUBLISHED'
                WHERE i.is_active = TRUE
                GROUP BY i.id
                HAVING COUNT(c.id) > 0
                ORDER BY i.sort_order ASC, i.name_en ASC
                LIMIT %s OFFSET %s
                """,
                (style_id, limit, offset),
            )
            rows = await cur.fetchall()
            return [
                InstructorSummary(
                    id=str(r["id"]),
                    name_en=str(r["name_en"]),
                    name_fa=str(r["name_fa"]),
                    bio_fa=r["bio_fa"],
                    avatar_file_id=r["avatar_file_id"],
                    sort_order=int(r["sort_order"]),
                    published_course_count=int(r["published_course_count"]),
                )
                for r in rows
            ]

    async def list_published_courses_by_instructor(
        self, instructor_id: str, page: int, limit: int
    ) -> list[CourseSummary]:
        offset = max(0, (page - 1) * limit)
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                SELECT c.id, c.style_id, c.instructor_id, c.title_en, c.title_fa,
                       c.description_fa, c.level, c.price_irr, c.status,
                       (SELECT COUNT(*)::int FROM chapters ch WHERE ch.course_id = c.id) AS chapter_count,
                       (SELECT COUNT(*)::int FROM lessons l
                        JOIN chapters ch2 ON ch2.id = l.chapter_id
                        WHERE l.course_id = c.id AND ch2.is_hidden = FALSE AND l.visibility <> 'HIDDEN') AS visible_lesson_count
                FROM courses c
                WHERE c.instructor_id = %s AND c.status = 'PUBLISHED'
                ORDER BY c.sort_order ASC, c.title_en ASC
                LIMIT %s OFFSET %s
                """,
                (instructor_id, limit, offset),
            )
            return [_row_to_course(r) for r in await cur.fetchall()]

    async def get_course_by_id(self, course_id: str) -> CourseSummary | None:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                SELECT c.id, c.style_id, c.instructor_id, c.title_en, c.title_fa,
                       c.description_fa, c.level, c.price_irr, c.status,
                       (SELECT COUNT(*)::int FROM chapters ch WHERE ch.course_id = c.id) AS chapter_count,
                       (SELECT COUNT(*)::int FROM lessons l
                        JOIN chapters ch2 ON ch2.id = l.chapter_id
                        WHERE l.course_id = c.id AND ch2.is_hidden = FALSE AND l.visibility <> 'HIDDEN') AS visible_lesson_count
                FROM courses c
                WHERE c.id = %s
                """,
                (course_id,),
            )
            row = await cur.fetchone()
            return _row_to_course(row) if row else None

    async def list_chapters_and_lessons(self, course_id: str) -> list[LessonRecord]:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                SELECT l.id, l.chapter_id, l.course_id, l.title_fa, l.title_en,
                       l.description_fa, l.spoiler_tip_fa, l.visibility,
                       ch.is_hidden AS chapter_hidden, c.status AS course_status, l.sort_order
                FROM lessons l
                JOIN chapters ch ON ch.id = l.chapter_id
                JOIN courses c ON c.id = l.course_id
                WHERE l.course_id = %s
                ORDER BY ch.sort_order ASC, l.sort_order ASC
                """,
                (course_id,),
            )
            return [
                LessonRecord(
                    id=str(r["id"]),
                    chapter_id=str(r["chapter_id"]),
                    course_id=str(r["course_id"]),
                    title_fa=str(r["title_fa"]),
                    title_en=r["title_en"],
                    description_fa=r["description_fa"],
                    spoiler_tip_fa=r["spoiler_tip_fa"],
                    visibility=r["visibility"],
                    chapter_hidden=bool(r["chapter_hidden"]),
                    course_status=r["course_status"],
                    sort_order=int(r["sort_order"]),
                )
                for r in await cur.fetchall()
            ]

    async def get_lesson_by_id(self, lesson_id: str) -> LessonRecord | None:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                SELECT l.id, l.chapter_id, l.course_id, l.title_fa, l.title_en,
                       l.description_fa, l.spoiler_tip_fa, l.visibility,
                       ch.is_hidden AS chapter_hidden, c.status AS course_status, l.sort_order
                FROM lessons l
                JOIN chapters ch ON ch.id = l.chapter_id
                JOIN courses c ON c.id = l.course_id
                WHERE l.id = %s
                """,
                (lesson_id,),
            )
            r = await cur.fetchone()
            if r is None:
                return None
            return LessonRecord(
                id=str(r["id"]),
                chapter_id=str(r["chapter_id"]),
                course_id=str(r["course_id"]),
                title_fa=str(r["title_fa"]),
                title_en=r["title_en"],
                description_fa=r["description_fa"],
                spoiler_tip_fa=r["spoiler_tip_fa"],
                visibility=r["visibility"],
                chapter_hidden=bool(r["chapter_hidden"]),
                course_status=r["course_status"],
                sort_order=int(r["sort_order"]),
            )

    async def list_lesson_assets(self, lesson_id: str) -> list[LessonAssetRecord]:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                SELECT id, lesson_id, asset_type, title_fa, text_content,
                       telegram_file_id, vault_channel_id, vault_message_id,
                       storage_key, duration_sec, sort_order
                FROM lesson_assets
                WHERE lesson_id = %s
                ORDER BY sort_order ASC
                """,
                (lesson_id,),
            )
            return [
                LessonAssetRecord(
                    id=str(r["id"]),
                    lesson_id=str(r["lesson_id"]),
                    asset_type=r["asset_type"],
                    title_fa=r["title_fa"],
                    text_content=r["text_content"],
                    telegram_file_id=r["telegram_file_id"],
                    vault_channel_id=int(r["vault_channel_id"]) if r["vault_channel_id"] is not None else None,
                    vault_message_id=int(r["vault_message_id"]) if r["vault_message_id"] is not None else None,
                    storage_key=r["storage_key"],
                    duration_sec=int(r["duration_sec"]) if r["duration_sec"] is not None else None,
                    sort_order=int(r["sort_order"]),
                )
                for r in await cur.fetchall()
            ]

    async def set_lesson_visibility(self, lesson_id: str, visibility: LessonVisibility) -> None:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                "UPDATE lessons SET visibility = %s WHERE id = %s",
                (visibility, lesson_id),
            )

    async def set_course_status(self, course_id: str, status: CourseStatus) -> None:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                "UPDATE courses SET status = %s, updated_at = NOW() WHERE id = %s",
                (status, course_id),
            )
