"""Persistence contract for tax questions, calculations and verification results."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from finbot.domain.models.tax import (
    Conversation,
    ConversationItem,
    TaxCalculation,
    TaxQuery,
    VerificationResult,
)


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

    async def add_conversation(self, conversation: Conversation) -> None:
        """Record a new conversation."""
        ...

    async def get_conversation(
        self, conversation_id: UUID, *, for_update: bool = False
    ) -> Conversation | None:
        """One conversation, or None."""
        ...

    async def save_conversation(self, conversation: Conversation) -> None:
        """Persist a conversation's last activity and title."""
        ...

    async def delete_conversation(self, conversation_id: UUID) -> None:
        """Delete a conversation with its questions and items, not the work linked to it."""
        ...

    async def list_conversations(self, user_id: UUID, *, limit: int = 50) -> Sequence[Conversation]:
        """The user's conversations, most recently active first."""
        ...

    async def add_item(self, item: ConversationItem) -> None:
        """Link work to a conversation; linking the same subject twice changes nothing."""
        ...

    async def remove_item(self, conversation_id: UUID, item_id: UUID) -> bool:
        """Unlink one item from a conversation; the work itself stays. False if absent."""
        ...

    async def list_items(self, conversation_id: UUID) -> Sequence[ConversationItem]:
        """A conversation's items, oldest first."""
        ...

    async def list_items_for_user(self, user_id: UUID) -> Sequence[ConversationItem]:
        """Every item in the user's conversations, oldest first."""
        ...

    async def count_for_user(self, user_id: UUID) -> tuple[int, int]:
        """How many questions and calculations the user has."""
        ...

    async def delete_for_user(self, user_id: UUID) -> tuple[int, int]:
        """Delete every question and calculation of the user; returns how many of each."""
        ...
