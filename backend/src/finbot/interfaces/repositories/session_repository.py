from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from finbot.domain.models.credentials import RefreshSession


class ISessionRepository(Protocol):
    async def add(self, session: RefreshSession) -> None: ...

    async def get_by_hash(
        self, token_hash: str, *, for_update: bool = False
    ) -> RefreshSession | None: ...

    async def revoke(self, token_id: UUID, at: datetime) -> None: ...

    async def revoke_all_for_user(self, user_id: UUID, at: datetime) -> int: ...

    async def count_active_for_user(self, user_id: UUID, now: datetime) -> int: ...
