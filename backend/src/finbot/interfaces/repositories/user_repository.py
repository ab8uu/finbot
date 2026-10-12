"""Persistence contract for the User aggregate."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from finbot.domain.models.user import User


class IUserRepository(Protocol):
    """Store and load users. Emails are compared in their normalised form."""

    async def add(self, user: User) -> None:
        """Insert a new user."""
        ...

    async def get(self, user_id: UUID, *, for_update: bool = False) -> User | None:
        """Load by id; ``for_update`` locks the row for the rest of the transaction."""
        ...

    async def get_by_email(self, email: str, *, for_update: bool = False) -> User | None:
        """Load by normalised email; ``for_update`` serialises concurrent logins."""
        ...

    async def save(self, user: User) -> None:
        """Persist every mutable field of an existing user."""
        ...
