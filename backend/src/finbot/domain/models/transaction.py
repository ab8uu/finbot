from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from finbot.domain.enums import (
    REQUIRED_RECORD_FIELDS,
    DateFormat,
    ImportFileFormat,
    ImportStatus,
    MappingSource,
    RecordField,
)
from finbot.domain.exceptions import FieldValidationError, InvalidImportStateError

MAX_IMPORT_BYTES = 20 * 1024 * 1024
MAX_IMPORT_ROWS = 50_000
IMPORT_BATCH_ROWS = 5_000
PREVIEW_ROW_COUNT = 5
MAX_SOURCE_FILENAME_LENGTH = 255
MAX_HEADER_LENGTH = 100
MAX_CATEGORY_LENGTH = 64
MAX_RECORD_TEXT_LENGTH = 500
UNMAPPED_IMPORT_LIFETIME = timedelta(hours=24)
UPLOADED_FILE_PART = "uploaded-file"
REJECTED_ROWS_PART = "rejected-rows"

_S = ImportStatus
_TRANSITIONS: dict[ImportStatus, frozenset[ImportStatus]] = {
    _S.AWAITING_MAPPING: frozenset({_S.IMPORTING, _S.EXPIRED, _S.CANCELLED}),
    _S.IMPORTING: frozenset({_S.IMPORTED, _S.FAILED, _S.CANCELLED}),
    _S.IMPORTED: frozenset(),
    _S.FAILED: frozenset(),
    _S.EXPIRED: frozenset(),
    _S.CANCELLED: frozenset(),
}


def import_storage_ref(import_id: UUID) -> str:
    return f"imports/{import_id}/{UPLOADED_FILE_PART}"


def import_context(import_id: UUID, part: str) -> bytes:
    return f"{import_id}:{part}".encode()


def record_context(record_id: UUID, field: RecordField) -> bytes:
    return f"{record_id}:{field.value}".encode()


def header_signature(headers: Sequence[str]) -> str:
    normalised = "\x1f".join(" ".join(header.casefold().split()) for header in headers)
    return hashlib.sha256(normalised.encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class ColumnMapping:
    columns: Mapping[RecordField, str]
    date_format: DateFormat

    def column_of(self, field: RecordField) -> str | None:
        return self.columns.get(field)

    def check_against(self, headers: Sequence[str]) -> None:
        for field in sorted(REQUIRED_RECORD_FIELDS):
            if not self.columns.get(field):
                raise FieldValidationError(f"mapping.{field.value}", ["required"])
        seen: set[str] = set()
        for field, header in sorted(self.columns.items()):
            if header not in headers:
                raise FieldValidationError(f"mapping.{field.value}", ["unknown_column"])
            if header in seen:
                raise FieldValidationError(f"mapping.{field.value}", ["column_used_twice"])
            seen.add(header)


@dataclass(frozen=True, slots=True)
class RejectedRow:
    row_number: int
    reason: str
    field: RecordField | None = None


@dataclass(frozen=True, slots=True)
class TransactionImport:
    import_id: UUID
    user_id: UUID
    source_filename: str
    file_format: ImportFileFormat
    status: ImportStatus
    headers: tuple[str, ...]
    header_signature: str
    total_rows: int
    uploaded_at: datetime
    storage_ref: str | None
    wrapped_data_key: bytes | None
    mapping: ColumnMapping | None = None
    mapping_source: MappingSource | None = None
    processed_rows: int = 0
    accepted_count: int = 0
    rejected_count: int = 0
    rejected_rows: tuple[RejectedRow, ...] = ()
    rejected_values: bytes | None = None
    completed_at: datetime | None = None
    failure_reason: str | None = None

    @property
    def is_finished(self) -> bool:
        return not _TRANSITIONS[self.status]

    @property
    def batch_count(self) -> int:
        return max(1, -(-self.total_rows // IMPORT_BATCH_ROWS))

    def is_expired(self, now: datetime) -> bool:
        return (
            self.status is ImportStatus.AWAITING_MAPPING
            and now - self.uploaded_at >= UNMAPPED_IMPORT_LIFETIME
        )

    def mapping_confirmed(self, mapping: ColumnMapping) -> TransactionImport:
        mapping.check_against(self.headers)
        return replace(self._moved_to(ImportStatus.IMPORTING), mapping=mapping)

    def restarted(self) -> TransactionImport:
        self._require(ImportStatus.IMPORTING)
        return replace(self, processed_rows=0, accepted_count=0, rejected_count=0)

    def batch_stored(self, accepted: int, rejected: int) -> TransactionImport:
        self._require(ImportStatus.IMPORTING)
        return replace(
            self,
            processed_rows=self.processed_rows + accepted + rejected,
            accepted_count=self.accepted_count + accepted,
            rejected_count=self.rejected_count + rejected,
        )

    def imported(
        self, now: datetime, rejected_rows: tuple[RejectedRow, ...], rejected_values: bytes | None
    ) -> TransactionImport:
        return replace(
            self._moved_to(ImportStatus.IMPORTED),
            completed_at=now,
            rejected_rows=rejected_rows,
            rejected_values=rejected_values,
            storage_ref=None,
        )

    def failed(self, now: datetime, reason: str) -> TransactionImport:
        return replace(
            self._moved_to(ImportStatus.FAILED),
            completed_at=now,
            failure_reason=reason,
            storage_ref=None,
            processed_rows=0,
            accepted_count=0,
            rejected_count=0,
        )

    def expired(self, now: datetime) -> TransactionImport:
        return replace(
            self._moved_to(ImportStatus.EXPIRED),
            completed_at=now,
            storage_ref=None,
            wrapped_data_key=None,
        )

    def content_destroyed(self, now: datetime) -> TransactionImport:
        stopped = self if self.is_finished else self._moved_to(ImportStatus.CANCELLED)
        return replace(
            stopped,
            completed_at=stopped.completed_at or now,
            storage_ref=None,
            wrapped_data_key=None,
            rejected_values=None,
        )

    def _moved_to(self, status: ImportStatus) -> TransactionImport:
        if status not in _TRANSITIONS[self.status]:
            raise InvalidImportStateError(f"cannot move from {self.status} to {status}")
        return replace(self, status=status)

    def _require(self, status: ImportStatus) -> None:
        if self.status is not status:
            raise InvalidImportStateError(f"import is {self.status}, not {status}")


@dataclass(frozen=True, slots=True)
class TransactionRecord:
    record_id: UUID
    user_id: UUID
    import_id: UUID
    row_number: int
    record_date: date
    amount: Decimal
    description: bytes
    category: str | None = None
    counterparty: bytes | None = None
    reference: bytes | None = None
