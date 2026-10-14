"""Contract for the transaction aggregate: imports and the records they produced."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol
from uuid import UUID

from finbot.domain.models.transaction import ColumnMapping, TransactionImport, TransactionRecord


class ITransactionRepository(Protocol):
    """Imports and records, inside the caller's unit of work."""

    async def add_import(self, transaction_import: TransactionImport) -> None:
        """Store a newly uploaded import."""
        ...

    async def get_import(
        self, import_id: UUID, *, for_update: bool = False
    ) -> TransactionImport | None:
        """One import, or None. Lock it when about to change its state."""
        ...

    async def save_import(self, transaction_import: TransactionImport) -> None:
        """Persist an import's new state."""
        ...

    async def list_imports_for_user(self, user_id: UUID) -> Sequence[TransactionImport]:
        """The user's imports, newest first."""
        ...

    async def latest_mapping_for(
        self, user_id: UUID, header_signature: str
    ) -> ColumnMapping | None:
        """UC-07 A1.3: the mapping of the user's latest finished import with this layout."""
        ...

    async def list_unmapped_before(self, uploaded_before: datetime) -> Sequence[TransactionImport]:
        """Uploads still waiting for a mapping since before ``uploaded_before``."""
        ...

    async def list_with_content_for_user(
        self, user_id: UUID, *, for_update: bool = False
    ) -> Sequence[TransactionImport]:
        """Imports still holding a data key, which consent withdrawal destroys (UC-03 A2.3)."""
        ...

    async def add_records(self, records: Sequence[TransactionRecord]) -> None:
        """Store one batch of accepted rows."""
        ...

    async def delete_records_of_import(self, import_id: UUID) -> int:
        """Remove every record an import produced; returns how many."""
        ...

    async def delete_records_for_user(self, user_id: UUID) -> int:
        """Remove every record the user imported; returns how many."""
        ...

    async def list_records(self, import_ids: Sequence[UUID]) -> Sequence[TransactionRecord]:
        """The records of these imports, by import and then row number."""
        ...

    async def count_records(self, import_id: UUID) -> int:
        """How many records an import currently holds."""
        ...

    async def get_record(
        self, record_id: UUID, *, for_update: bool = False
    ) -> TransactionRecord | None:
        """One record, or None."""
        ...

    async def save_record(self, record: TransactionRecord) -> None:
        """Persist a corrected record (UC-09 step 5)."""
        ...

    async def delete_record(self, record_id: UUID) -> None:
        """Remove one record, e.g. a duplicate the user resolved (UC-09 step 5)."""
        ...
