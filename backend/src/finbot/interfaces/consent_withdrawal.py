"""Extension point for UC-03 A2.3: each aggregate holding user content takes part.

Consent withdrawal reaches documents (M2), transaction records (M3) and tax
queries (M5). Rather than stubbing tables before they exist, each milestone
registers one participant for the data it introduces, with its own tests.
"""

from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from finbot.interfaces.repositories.unit_of_work import IUnitOfWork


class IConsentWithdrawalParticipant(Protocol):
    """One kind of user content and what withdrawal does to it."""

    @property
    def subject(self) -> str:
        """Stable name of the content kind, e.g. ``documents``."""
        ...

    async def count_affected(self, user_id: UUID, unit_of_work: IUnitOfWork) -> int:
        """How many records withdrawal would change - shown before the user confirms."""
        ...

    async def withdraw(self, user_id: UUID, unit_of_work: IUnitOfWork, now: datetime) -> int:
        """Apply the withdrawal rules inside the caller's transaction; return records changed."""
        ...
