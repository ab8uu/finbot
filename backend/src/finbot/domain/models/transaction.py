"""Transaction imports and the records they produce (UC-07, brief section 7).

An import moves from upload to stored records in two user steps: the file is
previewed and a mapping proposed, then the user confirms the mapping and the
worker stores the rows in batches. The confirmed mapping stays on the import
so a later file with the same header layout can reuse it (A1.3), and the row
counts stay on it even after consent withdrawal deletes the rows themselves.

Free text in a record (description, counterparty, reference) can name people
and accounts, so it is held encrypted with the import's data key, as names on
a document are (brief section 8); dates, amounts and categories are plain.
"""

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

# UC-07 precondition 2 and E4.6.
MAX_IMPORT_BYTES = 20 * 1024 * 1024
MAX_IMPORT_ROWS = 50_000
IMPORT_BATCH_ROWS = 5_000
PREVIEW_ROW_COUNT = 5
MAX_SOURCE_FILENAME_LENGTH = 255
MAX_HEADER_LENGTH = 100
MAX_CATEGORY_LENGTH = 64
MAX_RECORD_TEXT_LENGTH = 500
# An upload nobody maps is deleted after this long; it is an encrypted copy of the file.
UNMAPPED_IMPORT_LIFETIME = timedelta(hours=24)
# Where the uploaded file is kept, encrypted, until the worker has imported it.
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
    """Where an import's uploaded file is kept, encrypted, in the blob store."""
    return f"imports/{import_id}/{UPLOADED_FILE_PART}"


def import_context(import_id: UUID, part: str) -> bytes:
    """Encryption context binding a ciphertext to its import and role."""
    return f"{import_id}:{part}".encode()


def record_context(record_id: UUID, field: RecordField) -> bytes:
    """Encryption context binding a record's text to the record and the field."""
    return f"{record_id}:{field.value}".encode()


def header_signature(headers: Sequence[str]) -> str:
    """A fingerprint of a header layout, blind to case and spacing (UC-07 A1.3)."""
    normalised = "\x1f".join(" ".join(header.casefold().split()) for header in headers)
    return hashlib.sha256(normalised.encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class ColumnMapping:
    """Which column feeds which system field, and how the dates are written."""

    columns: Mapping[RecordField, str]
    date_format: DateFormat

    def column_of(self, field: RecordField) -> str | None:
        """The header mapped to ``field``, if any."""
        return self.columns.get(field)

    def check_against(self, headers: Sequence[str]) -> None:
        """UC-07 E2.4: required fields mapped, to real columns, each column once."""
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
    """UC-07 post-condition 3: which row was refused and why. No cell values here."""

    row_number: int
    reason: str
    field: RecordField | None = None


@dataclass(frozen=True, slots=True)
class TransactionImport:
    """One uploaded record file and what became of it."""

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
        """Nothing more will happen to this import."""
        return not _TRANSITIONS[self.status]

    @property
    def batch_count(self) -> int:
        """How many batches the rows are stored in (UC-07 E4.6)."""
        return max(1, -(-self.total_rows // IMPORT_BATCH_ROWS))

    def is_expired(self, now: datetime) -> bool:
        """Left waiting for a mapping longer than an upload is kept."""
        return (
            self.status is ImportStatus.AWAITING_MAPPING
            and now - self.uploaded_at >= UNMAPPED_IMPORT_LIFETIME
        )

    def mapping_confirmed(self, mapping: ColumnMapping) -> TransactionImport:
        """UC-07 step 4: the user's mapping, checked against the file's headers."""
        mapping.check_against(self.headers)
        return replace(self._moved_to(ImportStatus.IMPORTING), mapping=mapping)

    def restarted(self) -> TransactionImport:
        """A retried import starts again from the first row; earlier batches are removed."""
        self._require(ImportStatus.IMPORTING)
        return replace(self, processed_rows=0, accepted_count=0, rejected_count=0)

    def batch_stored(self, accepted: int, rejected: int) -> TransactionImport:
        """One batch of rows is stored; progress the owner can see (UC-07 E4.6)."""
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
        """Every row stored or refused; the uploaded file is no longer needed."""
        return replace(
            self._moved_to(ImportStatus.IMPORTED),
            completed_at=now,
            rejected_rows=rejected_rows,
            rejected_values=rejected_values,
            storage_ref=None,
        )

    def failed(self, now: datetime, reason: str) -> TransactionImport:
        """Given up after the retries; nothing from it is kept but the record of it."""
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
        """Never mapped; the uploaded file goes."""
        return replace(
            self._moved_to(ImportStatus.EXPIRED),
            completed_at=now,
            storage_ref=None,
            wrapped_data_key=None,
        )

    def content_destroyed(self, now: datetime) -> TransactionImport:
        """UC-03 A2.3: the key and every value go; filename and counts stay."""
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
    """One accepted row. The text fields are ciphertext under the import's data key."""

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
