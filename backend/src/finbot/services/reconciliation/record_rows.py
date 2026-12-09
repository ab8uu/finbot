from __future__ import annotations

import csv
import io
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from finbot.domain.enums import RecordField
from finbot.domain.field_values import ValueFormatError
from finbot.domain.models.transaction import (
    MAX_CATEGORY_LENGTH,
    MAX_RECORD_TEXT_LENGTH,
    ColumnMapping,
    RejectedRow,
)
from finbot.domain.record_values import parse_record_amount, parse_record_date
from finbot.services.reconciliation.record_file import RecordRow

REQUIRED = "required"
TOO_LONG = "too_long"
REASON_HEADER = "FinBot rejection reason"
ROW_HEADER = "Original row"
_TEXT_LIMITS = {
    RecordField.DESCRIPTION: MAX_RECORD_TEXT_LENGTH,
    RecordField.COUNTERPARTY: MAX_RECORD_TEXT_LENGTH,
    RecordField.REFERENCE: MAX_RECORD_TEXT_LENGTH,
    RecordField.CATEGORY: MAX_CATEGORY_LENGTH,
}


@dataclass(frozen=True, slots=True)
class ParsedRecord:
    row_number: int
    record_date: date
    amount: Decimal
    description: str
    category: str | None = None
    counterparty: str | None = None
    reference: str | None = None


@dataclass(frozen=True, slots=True)
class RowRejection:
    rejected: RejectedRow
    cells: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RowVerdicts:
    accepted: tuple[ParsedRecord, ...]
    rejected: tuple[RowRejection, ...]


class _RowRejectedError(Exception):
    def __init__(self, field: RecordField, reason: str) -> None:
        super().__init__(reason)
        self.field = field
        self.reason = reason


def validate_rows(
    headers: Sequence[str], rows: Sequence[RecordRow], mapping: ColumnMapping
) -> RowVerdicts:
    columns = {field: headers.index(header) for field, header in mapping.columns.items()}
    accepted: list[ParsedRecord] = []
    rejected: list[RowRejection] = []
    for row in rows:
        try:
            accepted.append(_parsed(row, columns, mapping))
        except _RowRejectedError as refusal:
            rejected.append(
                RowRejection(RejectedRow(row.row_number, refusal.reason, refusal.field), row.cells)
            )
    return RowVerdicts(tuple(accepted), tuple(rejected))


def rejected_rows_file(headers: Sequence[str], rejections: Sequence[RowRejection]) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow([*headers, ROW_HEADER, REASON_HEADER])
    for rejection in rejections:
        found = rejection.rejected
        reason = f"{found.field.value}: {found.reason}" if found.field else found.reason
        writer.writerow([*rejection.cells, found.row_number, reason])
    return buffer.getvalue().encode("utf-8-sig")


def _parsed(
    row: RecordRow, columns: dict[RecordField, int], mapping: ColumnMapping
) -> ParsedRecord:
    def cell(field: RecordField) -> str | None:
        index = columns.get(field)
        text = row.cells[index] if index is not None else ""
        if not text:
            return None
        limit = _TEXT_LIMITS.get(field)
        if limit is not None and len(text) > limit:
            raise _RowRejectedError(field, TOO_LONG)
        return text

    def required(field: RecordField) -> str:
        text = cell(field)
        if text is None:
            raise _RowRejectedError(field, REQUIRED)
        return text

    try:
        record_date = parse_record_date(required(RecordField.DATE), mapping.date_format)
    except ValueFormatError as error:
        raise _RowRejectedError(RecordField.DATE, error.code) from error
    try:
        amount = parse_record_amount(required(RecordField.AMOUNT))
    except ValueFormatError as error:
        raise _RowRejectedError(RecordField.AMOUNT, error.code) from error
    return ParsedRecord(
        row_number=row.row_number,
        record_date=record_date,
        amount=amount,
        description=required(RecordField.DESCRIPTION),
        category=cell(RecordField.CATEGORY),
        counterparty=cell(RecordField.COUNTERPARTY),
        reference=cell(RecordField.REFERENCE),
    )
