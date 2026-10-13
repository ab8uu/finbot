"""Contract for the document aggregate: a document and its extracted fields."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from finbot.domain.models.document import FinancialDocument
from finbot.domain.models.extracted_field import ExtractedField


class IDocumentRepository(Protocol):
    """Documents and their fields, inside the caller's unit of work."""

    async def add(self, document: FinancialDocument) -> None:
        """Store a newly uploaded document."""
        ...

    async def get(self, document_id: UUID, *, for_update: bool = False) -> FinancialDocument | None:
        """One document, or None. Lock it when about to change its state."""
        ...

    async def list_for_user(self, user_id: UUID) -> Sequence[FinancialDocument]:
        """The user's documents, newest first, excluding discarded ones."""
        ...

    async def list_undiscarded_for_user(
        self, user_id: UUID, *, for_update: bool = False
    ) -> Sequence[FinancialDocument]:
        """Every document consent withdrawal must discard (UC-03 A2.3)."""
        ...

    async def save(self, document: FinancialDocument) -> None:
        """Persist a document's new state."""
        ...

    async def replace_fields(self, document_id: UUID, fields: Sequence[ExtractedField]) -> None:
        """Set the document's fields to exactly ``fields`` (a re-run replaces, never merges)."""
        ...

    async def list_fields(self, document_id: UUID) -> Sequence[ExtractedField]:
        """Every field of the document, in extraction order."""
        ...

    async def save_field(self, field: ExtractedField) -> None:
        """Persist one field's correction or confirmation."""
        ...

    async def delete_fields(self, document_id: UUID) -> None:
        """Remove a discarded document's fields; the document row itself stays."""
        ...
