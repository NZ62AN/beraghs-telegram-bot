from __future__ import annotations

from beraghs.shared.kernel.errors import AccessDeniedError
from beraghs.shared.kernel.types import BankCardSnapshot, Role
from beraghs.shared.kernel.value_objects import validate_bank_card_snapshot

from .ports import SettingsRepositoryPort


class GetPaymentSettingsUseCase:
    def __init__(self, settings: SettingsRepositoryPort) -> None:
        self._settings = settings

    async def execute(self) -> BankCardSnapshot:
        return await self._settings.get_bank_card_settings()


class UpdateBankCardSettingsUseCase:
    """Updates dynamic bank card details in DB without mutating historical order snapshots."""

    def __init__(self, settings: SettingsRepositoryPort) -> None:
        self._settings = settings

    async def execute(
        self,
        *,
        actor_role: Role,
        actor_user_id: str,
        card_number: str,
        card_holder: str,
        payment_note: str,
    ) -> BankCardSnapshot:
        if actor_role != "ADMIN":
            raise AccessDeniedError("ADMIN_ONLY", "Only administrators can update payment settings.")
        validated = validate_bank_card_snapshot(
            BankCardSnapshot(
                card_number=card_number,
                card_holder=card_holder,
                payment_note=payment_note,
            )
        )
        await self._settings.update_bank_card_settings(validated, actor_user_id)
        return validated
