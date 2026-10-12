"""Persistence contract for single-use email links."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from finbot.domain.enums import EmailTokenPurpose
from finbot.domain.models.credentials import EmailToken


class IEmailTokenRepository(Protocol):
    """Confirmation and reset tokens, looked up by their hash."""

    async def add(self, token: EmailToken) -> None:
        """Store a newly issued link."""
        ...

    async def get_by_hash(self, token_hash: str, *, for_update: bool = False) -> EmailToken | None:
        """Find the link a presented token belongs to."""
        ...

    async def consume(self, token_id: UUID, at: datetime) -> None:
        """Mark a link used, so it can never work twice."""
        ...

    async def consume_unused_for_user(
        self, user_id: UUID, purpose: EmailTokenPurpose, at: datetime
    ) -> int:
        """Retire every outstanding link of one purpose, so only the newest works."""
        ...
