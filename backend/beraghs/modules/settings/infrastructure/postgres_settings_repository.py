from __future__ import annotations

import json

from beraghs.shared.db.postgres_uow import PostgresUnitOfWork
from beraghs.shared.kernel.types import BankCardSnapshot
from beraghs.shared.kernel.value_objects import validate_bank_card_snapshot

from ..application.ports import SettingsRepositoryPort


class PostgresSettingsRepository(SettingsRepositoryPort):
    def __init__(self, uow: PostgresUnitOfWork) -> None:
        self._uow = uow

    async def get_bank_card_settings(self) -> BankCardSnapshot:
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                "SELECT value_json FROM app_settings WHERE key = %s",
                ("bank_card",),
            )
            row = await cur.fetchone()
            if row is None:
                return BankCardSnapshot(
                    card_number="0000000000000000",
                    card_holder="UNCONFIGURED",
                    payment_note="Configure bank card inside /admin settings.",
                )
            val = row["value_json"]
            if isinstance(val, str):
                val = json.loads(val)
            return BankCardSnapshot(
                card_number=str(val["card_number"]),
                card_holder=str(val["card_holder"]),
                payment_note=str(val.get("payment_note", "")),
            )

    async def update_bank_card_settings(self, snapshot: BankCardSnapshot, updated_by: str) -> None:
        valid = validate_bank_card_snapshot(snapshot)
        payload = json.dumps(
            {
                "card_number": valid.card_number,
                "card_holder": valid.card_holder,
                "payment_note": valid.payment_note,
            }
        )
        async with await self._uow.open_connection() as conn, conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO app_settings (key, value_json, updated_by, updated_at)
                VALUES (%s, %s::jsonb, %s, NOW())
                ON CONFLICT (key) DO UPDATE SET
                    value_json = EXCLUDED.value_json,
                    updated_by = EXCLUDED.updated_by,
                    updated_at = NOW()
                """,
                ("bank_card", payload, updated_by),
            )
