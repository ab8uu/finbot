from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from finbot.domain.models.document import FinancialDocument
from finbot.domain.models.extracted_field import ExtractedField


class IDocumentRepository(Protocol):
    async def add(self, document: FinancialDocument) -> None: ...

    async def get(
        self, document_id: UUID, *, for_update: bool = False
    ) -> FinancialDocument | None: ...

    async def list_for_user(self, user_id: UUID) -> Sequence[FinancialDocument]: ...

    async def list_undiscarded_for_user(
        self, user_id: UUID, *, for_update: bool = False
    ) -> Sequence[FinancialDocument]: ...

    async def save(self, document: FinancialDocument) -> None: ...

    async def replace_fields(self, document_id: UUID, fields: Sequence[ExtractedField]) -> None: ...

    async def list_fields(self, document_id: UUID) -> Sequence[ExtractedField]: ...

    async def save_field(self, field: ExtractedField) -> None: ...

    async def delete_fields(self, document_id: UUID) -> None: ...
