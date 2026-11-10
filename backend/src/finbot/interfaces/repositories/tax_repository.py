"""Persistence contract for tax questions, calculations and verification results."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from finbot.domain.models.tax import TaxCalculation, TaxQuery, VerificationResult


class ITaxRepository(Protocol):
    """Questions and calculations with their citations; verification results are append-only."""

    async def add_query(self, query: TaxQuery) -> None:
        """Record a newly asked question."""
        ...

    async def get_query(self, query_id: UUID, *, for_update: bool = False) -> TaxQuery | None:
        """One question with its citations."""
        ...

    async def save_query(self, query: TaxQuery) -> None:
        """Persist a status change; citations are replaced by the question's own list."""
        ...

    async def list_queries(
        self, user_id: UUID, *, conversation_id: UUID | None = None, limit: int = 50
    ) -> Sequence[TaxQuery]:
        """The user's questions, newest first; one conversation's when it is given."""
        ...

    async def add_calculation(self, calculation: TaxCalculation) -> None:
        """Record a newly requested calculation."""
        ...

    async def get_calculation(
        self, calculation_id: UUID, *, for_update: bool = False
    ) -> TaxCalculation | None:
        """One calculation with its citations."""
        ...

    async def save_calculation(self, calculation: TaxCalculation) -> None:
        """Persist a status change; citations are replaced by the calculation's own list."""
        ...

    async def list_calculations(
        self, user_id: UUID, *, limit: int = 50
    ) -> Sequence[TaxCalculation]:
        """The user's calculations, newest first."""
        ...

    async def add_verification(self, result: VerificationResult) -> None:
        """Record one verdict."""
        ...

    async def count_for_user(self, user_id: UUID) -> tuple[int, int]:
        """How many questions and calculations the user has."""
        ...

    async def delete_for_user(self, user_id: UUID) -> tuple[int, int]:
        """Delete every question and calculation of the user; returns how many of each."""
        ...
