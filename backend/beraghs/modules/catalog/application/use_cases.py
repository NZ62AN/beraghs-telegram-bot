from __future__ import annotations

from dataclasses import dataclass

from beraghs.shared.kernel.errors import AccessDeniedError, ValidationError
from beraghs.shared.kernel.types import CourseStatus, LessonVisibility, Role

from .ports import CatalogRepositoryPort, CourseSummary, DanceStyleSummary, InstructorSummary

MAX_COURSES_PER_PAGE = 5


@dataclass(frozen=True, slots=True)
class PaginatedResult:
    items: list[CourseSummary]
    page: int
    limit: int
    has_next_page: bool


class ListActiveStylesUseCase:
    def __init__(self, catalog: CatalogRepositoryPort) -> None:
        self._catalog = catalog

    async def execute(self) -> list[DanceStyleSummary]:
        return await self._catalog.list_active_styles_with_published_courses()


class ListInstructorsForStyleUseCase:
    def __init__(self, catalog: CatalogRepositoryPort) -> None:
        self._catalog = catalog

    async def execute(
        self, *, style_id: str, page: int = 1, limit: int = 5
    ) -> list[InstructorSummary]:
        safe_page = max(1, page)
        safe_limit = min(max(1, limit), 10)
        return await self._catalog.list_instructors_for_style(style_id, safe_page, safe_limit)


class ListInstructorCoursesUseCase:
    """Enforces the product rule of maximum 5 published courses per Telegram menu page."""

    def __init__(self, catalog: CatalogRepositoryPort) -> None:
        self._catalog = catalog

    async def execute(
        self, *, instructor_id: str, page: int = 1, requested_limit: int = MAX_COURSES_PER_PAGE
    ) -> PaginatedResult:
        if page < 1:
            raise ValidationError("Page must be >= 1.")
        effective_limit = min(max(1, requested_limit), MAX_COURSES_PER_PAGE)
        # Fetch one extra record to know cleanly whether a next page exists
        fetched = await self._catalog.list_published_courses_by_instructor(
            instructor_id, page, effective_limit
        )
        next_page = await self._catalog.list_published_courses_by_instructor(
            instructor_id, page + 1, effective_limit
        )
        return PaginatedResult(
            items=fetched,
            page=page,
            limit=effective_limit,
            has_next_page=len(next_page) > 0,
        )


class SetLessonVisibilityUseCase:
    def __init__(self, catalog: CatalogRepositoryPort) -> None:
        self._catalog = catalog

    async def execute(
        self, *, actor_role: Role, lesson_id: str, visibility: LessonVisibility
    ) -> None:
        if actor_role != "ADMIN":
            raise AccessDeniedError("ADMIN_ONLY", "Only administrators can change lesson visibility.")
        await self._catalog.set_lesson_visibility(lesson_id, visibility)


class SetCourseStatusUseCase:
    def __init__(self, catalog: CatalogRepositoryPort) -> None:
        self._catalog = catalog

    async def execute(self, *, actor_role: Role, course_id: str, status: CourseStatus) -> None:
        if actor_role != "ADMIN":
            raise AccessDeniedError("ADMIN_ONLY", "Only administrators can change course status.")
        await self._catalog.set_course_status(course_id, status)
