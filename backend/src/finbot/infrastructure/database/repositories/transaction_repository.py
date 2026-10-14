"""ITransactionRepository over PostgreSQL.

The only place that knows how a column mapping and the rejected-row report
are laid out as JSON, and that a record's text lives in ciphertext columns.
A batch of records is written as one multi-row insert: UC-07 E4.6 stores up
to 5,000 rows at a time, and one round trip per row would dominate the run.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession

from finbot.domain.enums import DateFormat, ImportStatus, RecordField
from finbot.domain.models.transaction import (
    ColumnMapping,
    RejectedRow,
    TransactionImport,
    TransactionRecord,
)
from finbot.infrastructure.database.tables import transaction as tables

_Import = tables.TransactionImport
_Record = tables.TransactionRecord


class SqlTransactionRepository:
    """Imports and their records."""

    def __init__(self, session: AsyncSession) -> None:
        """Operates inside the unit of work's session and transaction."""
        self._session = session

    async def add_import(self, transaction_import: TransactionImport) -> None:
        """Store a newly uploaded import."""
        row = _Import(import_id=transaction_import.import_id)
        _copy_import(transaction_import, row)
        self._session.add(row)
        await self._session.flush()

    async def get_import(
        self, import_id: UUID, *, for_update: bool = False
    ) -> TransactionImport | None:
        """One import, optionally locked."""
        row = await self._import_row(import_id, for_update=for_update)
        return _to_import(row) if row is not None else None

    async def save_import(self, transaction_import: TransactionImport) -> None:
        """Persist the import's new state."""
        row = await self._import_row(transaction_import.import_id, for_update=False)
        if row is None:
            raise LookupError("import to save does not exist")
        _copy_import(transaction_import, row)
        await self._session.flush()

    async def list_imports_for_user(self, user_id: UUID) -> Sequence[TransactionImport]:
        """The user's imports, newest first."""
        statement = (
            select(_Import).where(_Import.user_id == user_id).order_by(_Import.uploaded_at.desc())
        )
        return [_to_import(row) for row in (await self._session.execute(statement)).scalars()]

    async def latest_mapping_for(
        self, user_id: UUID, header_signature: str
    ) -> ColumnMapping | None:
        """The mapping the user last confirmed for this header layout, if any import finished."""
        statement = (
            select(_Import.column_mapping)
            .where(
                _Import.user_id == user_id,
                _Import.header_signature == header_signature,
                _Import.status == ImportStatus.IMPORTED,
                _Import.column_mapping.is_not(None),
            )
            .order_by(_Import.completed_at.desc())
            .limit(1)
        )
        found = (await self._session.execute(statement)).scalar_one_or_none()
        return _mapping_of(found)

    async def list_unmapped_before(self, uploaded_before: datetime) -> Sequence[TransactionImport]:
        """Uploads nobody mapped in time."""
        statement = select(_Import).where(
            _Import.status == ImportStatus.AWAITING_MAPPING, _Import.uploaded_at < uploaded_before
        )
        return [_to_import(row) for row in (await self._session.execute(statement)).scalars()]

    async def list_with_content_for_user(
        self, user_id: UUID, *, for_update: bool = False
    ) -> Sequence[TransactionImport]:
        """Imports whose key still exists."""
        statement = select(_Import).where(
            _Import.user_id == user_id, _Import.encrypted_data_key.is_not(None)
        )
        if for_update:
            statement = statement.with_for_update()
        return [_to_import(row) for row in (await self._session.execute(statement)).scalars()]

    async def add_records(self, records: Sequence[TransactionRecord]) -> None:
        """One multi-row insert for the whole batch."""
        if records:
            await self._session.execute(insert(_Record), [_record_values(r) for r in records])

    async def delete_records_of_import(self, import_id: UUID) -> int:
        """Remove an import's records."""
        result = await self._session.execute(delete(_Record).where(_Record.import_id == import_id))
        return int(result.rowcount)  # type: ignore[attr-defined]

    async def delete_records_for_user(self, user_id: UUID) -> int:
        """Remove every record of the user."""
        result = await self._session.execute(delete(_Record).where(_Record.user_id == user_id))
        return int(result.rowcount)  # type: ignore[attr-defined]

    async def list_records(self, import_ids: Sequence[UUID]) -> Sequence[TransactionRecord]:
        """Records of the given imports, in file order."""
        if not import_ids:
            return []
        statement = (
            select(_Record)
            .where(_Record.import_id.in_(import_ids))
            .order_by(_Record.import_id, _Record.row_number)
        )
        return [_to_record(row) for row in (await self._session.execute(statement)).scalars()]

    async def count_records(self, import_id: UUID) -> int:
        """How many records the import holds now."""
        statement = select(func.count()).select_from(_Record).where(_Record.import_id == import_id)
        return int((await self._session.execute(statement)).scalar_one())

    async def get_record(
        self, record_id: UUID, *, for_update: bool = False
    ) -> TransactionRecord | None:
        """One record, optionally locked."""
        row = await self._record_row(record_id, for_update=for_update)
        return _to_record(row) if row is not None else None

    async def save_record(self, record: TransactionRecord) -> None:
        """Persist a corrected record."""
        row = await self._record_row(record.record_id, for_update=False)
        if row is None:
            raise LookupError("record to save does not exist")
        for column, value in _record_values(record).items():
            setattr(row, column, value)
        await self._session.flush()

    async def delete_record(self, record_id: UUID) -> None:
        """Remove one record."""
        await self._session.execute(delete(_Record).where(_Record.record_id == record_id))

    async def _import_row(self, import_id: UUID, *, for_update: bool) -> _Import | None:
        statement = select(_Import).where(_Import.import_id == import_id)
        if for_update:
            statement = statement.with_for_update()
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def _record_row(self, record_id: UUID, *, for_update: bool) -> _Record | None:
        statement = select(_Record).where(_Record.record_id == record_id)
        if for_update:
            statement = statement.with_for_update()
        return (await self._session.execute(statement)).scalar_one_or_none()


def _mapping_json(mapping: ColumnMapping | None) -> dict[str, Any] | None:
    if mapping is None:
        return None
    return {
        "columns": {field.value: header for field, header in sorted(mapping.columns.items())},
        "date_format": mapping.date_format.value,
    }


def _mapping_of(data: dict[str, Any] | None) -> ColumnMapping | None:
    if data is None:
        return None
    return ColumnMapping(
        columns={RecordField(field): str(header) for field, header in data["columns"].items()},
        date_format=DateFormat(data["date_format"]),
    )


def _rejected_json(row: RejectedRow) -> dict[str, Any]:
    return {
        "row_number": row.row_number,
        "reason": row.reason,
        "field": row.field.value if row.field is not None else None,
    }


def _rejected_of(data: dict[str, Any]) -> RejectedRow:
    field = data.get("field")
    return RejectedRow(
        row_number=int(data["row_number"]),
        reason=str(data["reason"]),
        field=RecordField(field) if field is not None else None,
    )


def _copy_import(transaction_import: TransactionImport, row: _Import) -> None:
    row.user_id = transaction_import.user_id
    row.source_filename = transaction_import.source_filename
    row.file_format = transaction_import.file_format
    row.status = transaction_import.status
    row.headers = list(transaction_import.headers)
    row.header_signature = transaction_import.header_signature
    row.column_mapping = _mapping_json(transaction_import.mapping)
    row.mapping_source = transaction_import.mapping_source
    row.total_rows = transaction_import.total_rows
    row.processed_rows = transaction_import.processed_rows
    row.accepted_count = transaction_import.accepted_count
    row.rejected_count = transaction_import.rejected_count
    row.rejected_rows = [_rejected_json(rejected) for rejected in transaction_import.rejected_rows]
    row.rejected_values = transaction_import.rejected_values
    row.storage_ref = transaction_import.storage_ref
    row.encrypted_data_key = transaction_import.wrapped_data_key
    row.failure_reason = transaction_import.failure_reason
    row.uploaded_at = transaction_import.uploaded_at
    row.completed_at = transaction_import.completed_at


def _to_import(row: _Import) -> TransactionImport:
    return TransactionImport(
        import_id=row.import_id,
        user_id=row.user_id,
        source_filename=row.source_filename,
        file_format=row.file_format,
        status=row.status,
        headers=tuple(row.headers),
        header_signature=row.header_signature,
        total_rows=row.total_rows,
        uploaded_at=row.uploaded_at,
        storage_ref=row.storage_ref,
        wrapped_data_key=row.encrypted_data_key,
        mapping=_mapping_of(row.column_mapping),
        mapping_source=row.mapping_source,
        processed_rows=row.processed_rows,
        accepted_count=row.accepted_count,
        rejected_count=row.rejected_count,
        rejected_rows=tuple(_rejected_of(rejected) for rejected in row.rejected_rows),
        rejected_values=row.rejected_values,
        completed_at=row.completed_at,
        failure_reason=row.failure_reason,
    )


def _record_values(record: TransactionRecord) -> dict[str, Any]:
    return {
        "record_id": record.record_id,
        "user_id": record.user_id,
        "import_id": record.import_id,
        "row_number": record.row_number,
        "record_date": record.record_date,
        "amount": record.amount,
        "category": record.category,
        "description_ciphertext": record.description,
        "counterparty_ciphertext": record.counterparty,
        "reference_ciphertext": record.reference,
    }


def _to_record(row: _Record) -> TransactionRecord:
    return TransactionRecord(
        record_id=row.record_id,
        user_id=row.user_id,
        import_id=row.import_id,
        row_number=row.row_number,
        record_date=row.record_date,
        amount=row.amount,
        description=row.description_ciphertext,
        category=row.category,
        counterparty=row.counterparty_ciphertext,
        reference=row.reference_ciphertext,
    )
