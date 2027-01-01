from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol

from beraghs.modules.catalog.application.ports import LessonAssetRecord


@dataclass(slots=True)
class LessonProgressRecord:
    student_id: str
    lesson_id: str
    course_id: str
    last_position_sec: int
    completed: bool
    last_viewed_at: datetime


class LessonProgressRepositoryPort(Protocol):
    async def upsert(self, progress: LessonProgressRecord) -> None: ...
    async def list_by_student_and_course(
        self, student_id: str, course_id: str
    ) -> list[LessonProgressRecord]: ...
    async def find_last_viewed_for_course(
        self, student_id: str, course_id: str
    ) -> LessonProgressRecord | None: ...


@dataclass(frozen=True, slots=True)
class SendProtectedAssetRequest:
    chat_id: int
    asset: LessonAssetRecord
    caption_html: str
    protect_content: Literal[True] = True

    def __post_init__(self) -> None:
        if self.protect_content is not True:
            raise ValueError("protect_content must always be True for paid media delivery.")


class MediaStoragePort(Protocol):
    async def deliver_protected_asset(self, req: SendProtectedAssetRequest) -> int:
        """Send asset with protect_content=True and return sent Telegram message_id."""
        ...
