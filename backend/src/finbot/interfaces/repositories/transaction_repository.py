from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol
from uuid import UUID

from finbot.domain.models.transaction import ColumnMapping, TransactionImport, TransactionRecord


class ITransactionRepository(Protocol):
    async def add_import(self, transaction_import: TransactionImport) -> None: ...

    async def get_import(
        self, import_id: UUID, *, for_update: bool = False
    ) -> TransactionImport | None: ...

    async def save_import(self, transaction_import: TransactionImport) -> None: ...

    async def list_imports_for_user(self, user_id: UUID) -> Sequence[TransactionImport]: ...

    async def latest_mapping_for(
        self, user_id: UUID, header_signature: str
    ) -> ColumnMapping | None: ...

    async def list_unmapped_before(
        self, uploaded_before: datetime
    ) -> Sequence[TransactionImport]: ...

    async def list_with_content_for_user(
        self, user_id: UUID, *, for_update: bool = False
    ) -> Sequence[TransactionImport]: ...

    async def add_records(self, records: Sequence[TransactionRecord]) -> None: ...

    async def delete_records_of_import(self, import_id: UUID) -> int: ...

    async def delete_records_for_user(self, user_id: UUID) -> int: ...

    async def list_records(self, import_ids: Sequence[UUID]) -> Sequence[TransactionRecord]: ...

    async def count_records(self, import_id: UUID) -> int: ...

    async def get_record(
        self, record_id: UUID, *, for_update: bool = False
    ) -> TransactionRecord | None: ...

    async def save_record(self, record: TransactionRecord) -> None: ...

    async def delete_record(self, record_id: UUID) -> None: ...
