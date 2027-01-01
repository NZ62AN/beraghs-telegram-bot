from __future__ import annotations

from dataclasses import replace

from ..application.ports import (
    LessonProgressRecord,
    LessonProgressRepositoryPort,
    MediaStoragePort,
    SendProtectedAssetRequest,
)


class FakeLessonProgressRepository(LessonProgressRepositoryPort):
    def __init__(self) -> None:
        self._store: dict[tuple[str, str], LessonProgressRecord] = {}

    async def upsert(self, progress: LessonProgressRecord) -> None:
        self._store[(progress.student_id, progress.lesson_id)] = replace(progress)

    async def list_by_student_and_course(
        self, student_id: str, course_id: str
    ) -> list[LessonProgressRecord]:
        items = [
            replace(p)
            for p in self._store.values()
            if p.student_id == student_id and p.course_id == course_id
        ]
        items.sort(key=lambda p: p.last_viewed_at)
        return items

    async def find_last_viewed_for_course(
        self, student_id: str, course_id: str
    ) -> LessonProgressRecord | None:
        items = await self.list_by_student_and_course(student_id, course_id)
        return items[-1] if items else None


class FakeMediaStorage(MediaStoragePort):
    def __init__(self) -> None:
        self.deliveries: list[SendProtectedAssetRequest] = []
        self._next_message_id = 1000

    async def deliver_protected_asset(self, req: SendProtectedAssetRequest) -> int:
        if req.protect_content is not True:
            raise ValueError("Paid media delivery must enforce protect_content=True.")
        self._next_message_id += 1
        self.deliveries.append(req)
        return self._next_message_id
