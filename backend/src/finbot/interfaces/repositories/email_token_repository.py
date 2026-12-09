from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from finbot.domain.enums import EmailTokenPurpose
from finbot.domain.models.credentials import EmailToken


class IEmailTokenRepository(Protocol):
    async def add(self, token: EmailToken) -> None: ...

    async def get_by_hash(
        self, token_hash: str, *, for_update: bool = False
    ) -> EmailToken | None: ...

    async def consume(self, token_id: UUID, at: datetime) -> None: ...

    async def consume_unused_for_user(
        self, user_id: UUID, purpose: EmailTokenPurpose, at: datetime
    ) -> int: ...
