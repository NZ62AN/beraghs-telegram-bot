from __future__ import annotations

import html
from dataclasses import dataclass

from beraghs.modules.catalog.application.ports import CatalogRepositoryPort
from beraghs.modules.enrollments.application.ports import EnrollmentRepositoryPort
from beraghs.shared.kernel.errors import AccessDeniedError

from .ports import LessonProgressRepositoryPort, MediaStoragePort, SendProtectedAssetRequest


@dataclass(frozen=True, slots=True)
class LessonAccessDecision:
    allowed: bool
    reason: str


@dataclass(frozen=True, slots=True)
class CourseProgressSummary:
    visible_total: int
    completed_count: int
    percent: int
    prev_lesson_id: str | None
    next_lesson_id: str | None


class EvaluateLessonAccessUseCase:
    """HIDDEN lessons, hidden chapters, or unpublished courses override active enrollments."""

    def __init__(
        self, catalog: CatalogRepositoryPort, enrollments: EnrollmentRepositoryPort
    ) -> None:
        self._catalog = catalog
        self._enrollments = enrollments

    async def execute(self, *, student_id: str, lesson_id: str) -> LessonAccessDecision:
        lesson = await self._catalog.get_lesson_by_id(lesson_id)
        if lesson is None:
            return LessonAccessDecision(allowed=False, reason="LESSON_NOT_FOUND")
        if lesson.course_status != "PUBLISHED":
            return LessonAccessDecision(allowed=False, reason="COURSE_NOT_PUBLISHED")
        if lesson.chapter_hidden or lesson.visibility == "HIDDEN":
            return LessonAccessDecision(allowed=False, reason="LESSON_HIDDEN")
        if lesson.visibility == "FREE_PREVIEW":
            return LessonAccessDecision(allowed=True, reason="FREE_PREVIEW")

        enrollment = await self._enrollments.find_by_student_and_course(student_id, lesson.course_id)
        if enrollment is not None and enrollment.status == "ACTIVE":
            return LessonAccessDecision(allowed=True, reason="ENROLLED")
        return LessonAccessDecision(allowed=False, reason="NOT_ENROLLED")


class DeliverLessonAssetsUseCase:
    """Enforces LessonAccessPolicy then sends every asset with protect_content=True."""

    def __init__(
        self,
        catalog: CatalogRepositoryPort,
        enrollments: EnrollmentRepositoryPort,
        media: MediaStoragePort,
    ) -> None:
        self._catalog = catalog
        self._policy = EvaluateLessonAccessUseCase(catalog, enrollments)
        self._media = media

    async def execute(self, *, student_id: str, chat_id: int, lesson_id: str) -> list[int]:
        decision = await self._policy.execute(student_id=student_id, lesson_id=lesson_id)
        if not decision.allowed:
            raise AccessDeniedError(decision.reason)

        lesson = await self._catalog.get_lesson_by_id(lesson_id)
        assets = await self._catalog.list_lesson_assets(lesson_id)
        caption_parts: list[str] = []
        if lesson is not None:
            caption_parts.append(f"<b>{html.escape(lesson.title_fa)}</b>")
            if lesson.spoiler_tip_fa:
                caption_parts.append(f"<tg-spoiler>{html.escape(lesson.spoiler_tip_fa)}</tg-spoiler>")
        caption_html = "\n\n".join(caption_parts)

        sent_ids: list[int] = []
        for asset in assets:
            msg_id = await self._media.deliver_protected_asset(
                SendProtectedAssetRequest(
                    chat_id=chat_id,
                    asset=asset,
                    caption_html=caption_html,
                    protect_content=True,
                )
            )
            sent_ids.append(msg_id)
        return sent_ids


class GetCourseProgressUseCase:
    """Computes completion % strictly over visible lessons and resolves prev/next navigation."""

    def __init__(
        self, catalog: CatalogRepositoryPort, progress: LessonProgressRepositoryPort
    ) -> None:
        self._catalog = catalog
        self._progress = progress

    async def execute(
        self,
        *,
        student_id: str,
        course_id: str,
        current_lesson_id: str | None = None,
    ) -> CourseProgressSummary:
        lessons = await self._catalog.list_chapters_and_lessons(course_id)
        visible = [
            l
            for l in lessons
            if l.course_status == "PUBLISHED" and not l.chapter_hidden and l.visibility != "HIDDEN"
        ]
        visible_ids = [l.id for l in visible]
        visible_set = set(visible_ids)

        records = await self._progress.list_by_student_and_course(student_id, course_id)
        completed_count = sum(1 for r in records if r.completed and r.lesson_id in visible_set)
        total = len(visible_ids)
        percent = round((completed_count / total) * 100) if total > 0 else 0

        prev_id: str | None = None
        next_id: str | None = None
        if current_lesson_id in visible_set:
            idx = visible_ids.index(current_lesson_id)
            if idx > 0:
                prev_id = visible_ids[idx - 1]
            if idx + 1 < total:
                next_id = visible_ids[idx + 1]

        return CourseProgressSummary(
            visible_total=total,
            completed_count=completed_count,
            percent=percent,
            prev_lesson_id=prev_id,
            next_lesson_id=next_id,
        )
