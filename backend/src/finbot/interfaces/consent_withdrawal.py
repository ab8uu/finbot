from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from finbot.interfaces.repositories.unit_of_work import IUnitOfWork


class IConsentWithdrawalParticipant(Protocol):
    @property
    def subject(self) -> str: ...

    async def count_affected(self, user_id: UUID, unit_of_work: IUnitOfWork) -> int: ...

    async def withdraw(self, user_id: UUID, unit_of_work: IUnitOfWork, now: datetime) -> int: ...
