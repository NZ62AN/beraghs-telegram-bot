from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from beraghs.shared.kernel.money import Money
from beraghs.shared.kernel.types import AssetType, CourseLevel, CourseStatus, LessonVisibility


@dataclass(slots=True)
class DanceStyleSummary:
    id: str
    title_en: str
    title_fa: str
    description_fa: str | None
    cover_file_id: str | None
    sort_order: int


@dataclass(slots=True)
class InstructorSummary:
    id: str
    name_en: str
    name_fa: str
    bio_fa: str | None
    avatar_file_id: str | None
    sort_order: int
    published_course_count: int


@dataclass(slots=True)
class CourseSummary:
    id: str
    style_id: str
    instructor_id: str
    title_en: str
    title_fa: str
    description_fa: str | None
    level: CourseLevel
    price: Money
    status: CourseStatus
    chapter_count: int
    visible_lesson_count: int


@dataclass(slots=True)
class LessonRecord:
    id: str
    chapter_id: str
    course_id: str
    title_fa: str
    title_en: str | None
    description_fa: str | None
    spoiler_tip_fa: str | None
    visibility: LessonVisibility
    chapter_hidden: bool
    course_status: CourseStatus
    sort_order: int


@dataclass(slots=True)
class LessonAssetRecord:
    id: str
    lesson_id: str
    asset_type: AssetType
    title_fa: str | None
    text_content: str | None
    telegram_file_id: str | None
    vault_channel_id: int | None
    vault_message_id: int | None
    storage_key: str | None
    duration_sec: int | None
    sort_order: int


class CatalogRepositoryPort(Protocol):
    async def list_active_styles_with_published_courses(self) -> list[DanceStyleSummary]: ...
    async def list_instructors_for_style(
        self, style_id: str, page: int, limit: int
    ) -> list[InstructorSummary]: ...
    async def list_published_courses_by_instructor(
        self, instructor_id: str, page: int, limit: int
    ) -> list[CourseSummary]:
        """Product rule: enforce page size cap of 5 courses per page in use cases."""
        ...
    async def get_course_by_id(self, course_id: str) -> CourseSummary | None: ...
    async def list_chapters_and_lessons(self, course_id: str) -> list[LessonRecord]: ...
    async def get_lesson_by_id(self, lesson_id: str) -> LessonRecord | None: ...
    async def list_lesson_assets(self, lesson_id: str) -> list[LessonAssetRecord]: ...
    async def set_lesson_visibility(self, lesson_id: str, visibility: LessonVisibility) -> None: ...
    async def set_course_status(self, course_id: str, status: CourseStatus) -> None: ...
