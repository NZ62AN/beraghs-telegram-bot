from __future__ import annotations

from ..kernel.ports import IdGeneratorPort
from ..kernel.value_objects import format_order_number


class FakeIdGenerator(IdGeneratorPort):
    def __init__(self, start_at: int = 0) -> None:
        self._counter = start_at

    def next_uuid(self) -> str:
        self._counter += 1
        return f"00000000-0000-4000-8000-{self._counter:012x}"

    def next_order_number(self, jalali_year: int, sequence: int) -> str:
        return str(format_order_number(jalali_year, sequence))

    def reset(self, start_at: int = 0) -> None:
        self._counter = start_at
