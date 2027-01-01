from __future__ import annotations

from beraghs.shared.kernel.types import BankCardSnapshot
from beraghs.shared.kernel.value_objects import validate_bank_card_snapshot

from ..application.ports import SettingsRepositoryPort


class FakeSettingsRepository(SettingsRepositoryPort):
    def __init__(self, initial: BankCardSnapshot | None = None) -> None:
        self._current = validate_bank_card_snapshot(
            initial
            or BankCardSnapshot(
                card_number="6037997100000001",
                card_holder="Beraghs Test Account",
                payment_note="Send receipt photo after card-to-card transfer.",
            )
        )
        self.last_updated_by: str | None = None

    async def get_bank_card_settings(self) -> BankCardSnapshot:
        return BankCardSnapshot(
            card_number=self._current.card_number,
            card_holder=self._current.card_holder,
            payment_note=self._current.payment_note,
        )

    async def update_bank_card_settings(self, snapshot: BankCardSnapshot, updated_by: str) -> None:
        self._current = validate_bank_card_snapshot(snapshot)
        self.last_updated_by = updated_by
