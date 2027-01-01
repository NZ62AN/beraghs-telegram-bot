from __future__ import annotations

from dataclasses import replace

from beraghs.shared.kernel.errors import NotFoundError
from beraghs.shared.kernel.types import CourseStatus, LessonVisibility

from ..application.ports import (
    CatalogRepositoryPort,
    CourseSummary,
    DanceStyleSummary,
    InstructorSummary,
    LessonAssetRecord,
    LessonRecord,
)


class FakeCatalogRepository(CatalogRepositoryPort):
    def __init__(
        self,
        *,
        styles: list[DanceStyleSummary] | None = None,
        instructors: list[InstructorSummary] | None = None,
        courses: list[CourseSummary] | None = None,
        lessons: list[LessonRecord] | None = None,
        assets: list[LessonAssetRecord] | None = None,
    ) -> None:
        self._styles = {s.id: replace(s) for s in (styles or [])}
        self._instructors = {i.id: replace(i) for i in (instructors or [])}
        self._courses = {c.id: replace(c) for c in (courses or [])}
        self._lessons = {l.id: replace(l) for l in (lessons or [])}
        self._assets = {a.id: replace(a) for a in (assets or [])}

    async def list_active_styles_with_published_courses(self) -> list[DanceStyleSummary]:
        active_ids = {c.style_id for c in self._courses.values() if c.status == "PUBLISHED"}
        return [
            replace(s)
            for s in sorted(self._styles.values(), key=lambda x: x.sort_order)
            if s.id in active_ids
        ]

    async def list_instructors_for_style(
        self, style_id: str, page: int, limit: int
    ) -> list[InstructorSummary]:
        counts: dict[str, int] = {}
        for c in self._courses.values():
            if c.style_id == style_id and c.status == "PUBLISHED":
                counts[c.instructor_id] = counts.get(c.instructor_id, 0) + 1
        items = [
            replace(i, published_course_count=counts[i.id])
            for i in sorted(self._instructors.values(), key=lambda x: x.sort_order)
            if counts.get(i.id, 0) > 0
        ]
        start = max(0, (page - 1) * limit)
        return items[start : start + limit]

    async def list_published_courses_by_instructor(
        self, instructor_id: str, page: int, limit: int
    ) -> list[CourseSummary]:
        items = [
            replace(c)
            for c in sorted(self._courses.values(), key=lambda x: x.title_en)
            if c.instructor_id == instructor_id and c.status == "PUBLISHED"
        ]
        start = max(0, (page - 1) * limit)
        return items[start : start + limit]

    async def get_course_by_id(self, course_id: str) -> CourseSummary | None:
        found = self._courses.get(course_id)
        return replace(found) if found else None

    async def list_chapters_and_lessons(self, course_id: str) -> list[LessonRecord]:
        return [
            replace(l)
            for l in sorted(self._lessons.values(), key=lambda x: x.sort_order)
            if l.course_id == course_id
        ]

    async def get_lesson_by_id(self, lesson_id: str) -> LessonRecord | None:
        found = self._lessons.get(lesson_id)
        return replace(found) if found else None

    async def list_lesson_assets(self, lesson_id: str) -> list[LessonAssetRecord]:
        return [
            replace(a)
            for a in sorted(self._assets.values(), key=lambda x: x.sort_order)
            if a.lesson_id == lesson_id
        ]

    async def set_lesson_visibility(self, lesson_id: str, visibility: LessonVisibility) -> None:
        existing = self._lessons.get(lesson_id)
        if existing is None:
            raise NotFoundError("Lesson", lesson_id)
        self._lessons[lesson_id] = replace(existing, visibility=visibility)
        course = self._courses.get(existing.course_id)
        if course is not None:
            visible_count = sum(
                1
                for l in self._lessons.values()
                if l.course_id == course.id and not l.chapter_hidden and l.visibility != "HIDDEN"
            )
            self._courses[course.id] = replace(course, visible_lesson_count=visible_count)

    async def set_course_status(self, course_id: str, status: CourseStatus) -> None:
        existing = self._courses.get(course_id)
        if existing is None:
            raise NotFoundError("Course", course_id)
        self._courses[course_id] = replace(existing, status=status)
        for lid, lesson in list(self._lessons.items()):
            if lesson.course_id == course_id:
                self._lessons[lid] = replace(lesson, course_status=status)
