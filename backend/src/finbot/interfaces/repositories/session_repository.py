"""Persistence contract for refresh sessions."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from finbot.domain.models.credentials import RefreshSession


class ISessionRepository(Protocol):
    """Refresh tokens, looked up by their hash."""

    async def add(self, session: RefreshSession) -> None:
        """Store a newly issued session."""
        ...

    async def get_by_hash(
        self, token_hash: str, *, for_update: bool = False
    ) -> RefreshSession | None:
        """Find the session a presented token belongs to."""
        ...

    async def revoke(self, token_id: UUID, at: datetime) -> None:
        """End one session."""
        ...

    async def revoke_all_for_user(self, user_id: UUID, at: datetime) -> int:
        """End every active session of a user; return how many were ended."""
        ...

    async def count_active_for_user(self, user_id: UUID, now: datetime) -> int:
        """How many of the user's sessions are neither revoked nor expired."""
        ...
