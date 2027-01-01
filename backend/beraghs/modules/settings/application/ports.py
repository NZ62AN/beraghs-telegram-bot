from __future__ import annotations

from typing import Protocol

from beraghs.shared.kernel.types import BankCardSnapshot


class SettingsRepositoryPort(Protocol):
    async def get_bank_card_settings(self) -> BankCardSnapshot: ...
    async def update_bank_card_settings(self, snapshot: BankCardSnapshot, updated_by: str) -> None: ...
