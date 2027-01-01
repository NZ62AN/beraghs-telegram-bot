from __future__ import annotations

from datetime import UTC, datetime, timedelta

from ..kernel.ports import ClockPort


class FakeClock(ClockPort):
    def __init__(self, initial: datetime | str = "2026-01-01T00:00:00+00:00") -> None:
        if isinstance(initial, str):
            self._current = datetime.fromisoformat(initial)
        else:
            self._current = initial
        if self._current.tzinfo is None:
            self._current = self._current.replace(tzinfo=UTC)

    def now(self) -> datetime:
        return self._current

    def set(self, next_dt: datetime | str) -> None:
        if isinstance(next_dt, str):
            self._current = datetime.fromisoformat(next_dt)
        else:
            self._current = next_dt
        if self._current.tzinfo is None:
            self._current = self._current.replace(tzinfo=UTC)

    def advance_seconds(self, seconds: int) -> None:
        self._current += timedelta(seconds=seconds)

    def advance_minutes(self, minutes: int) -> None:
        self._current += timedelta(minutes=minutes)

    def advance_days(self, days: int) -> None:
        self._current += timedelta(days=days)
