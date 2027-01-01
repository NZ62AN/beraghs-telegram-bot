from __future__ import annotations

from dataclasses import replace

from .ports import BotSessionRecord, BotSessionRepositoryPort


class FakeBotSessionRepository(BotSessionRepositoryPort):
    def __init__(self) -> None:
        self._sessions: dict[int, BotSessionRecord] = {}

    async def get(self, telegram_id: int) -> BotSessionRecord | None:
        found = self._sessions.get(telegram_id)
        if found is None:
            return None
        return replace(
            found,
            step_payload_json=dict(found.step_payload_json) if found.step_payload_json is not None else None,
        )

    async def save(self, session: BotSessionRecord) -> None:
        self._sessions[session.telegram_id] = replace(
            session,
            step_payload_json=dict(session.step_payload_json) if session.step_payload_json is not None else None,
        )
