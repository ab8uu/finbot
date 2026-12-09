from __future__ import annotations

from typing import Protocol
from uuid import UUID

from finbot.domain.models.user import User


class IUserRepository(Protocol):
    async def add(self, user: User) -> None: ...

    async def get(self, user_id: UUID, *, for_update: bool = False) -> User | None: ...

    async def get_by_email(self, email: str, *, for_update: bool = False) -> User | None: ...

    async def save(self, user: User) -> None: ...
