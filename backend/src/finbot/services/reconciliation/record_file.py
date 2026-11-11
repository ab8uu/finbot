"""Reading an uploaded record file into a header row and text cells (UC-07 steps 1-2).

Banks export CSV in whatever encoding and delimiter their software uses,
spreadsheets carry typed cells, and other software exports JSON: a list of
records, or an object holding one. Every key any record uses becomes a
column, in the order first seen; record N is row N + 1, as if the keys were
a header row. Both are reduced here to the same shape - a
header row and rows of stripped strings - so mapping and validation never
care which kind of file it was. A spreadsheet's date cell becomes an ISO date
and its number cell a plain decimal string, which the record parsers accept
whatever layout the user picks.

A file that cannot be read at all fails with the row and column where reading
stopped (E1.1), and nothing is imported. A cell that merely holds a bad value
is not a read failure: that row is rejected later and the rest continue (E3.5).
"""

from __future__ import annotations

import csv
import io
import json
import warnings
import zipfile
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from finbot.domain.enums import ImportFileFormat
from finbot.domain.exceptions import ImportFileError, TooManyRowsError
from finbot.domain.models.transaction import MAX_HEADER_LENGTH, MAX_IMPORT_ROWS

HEADER_ROW_NUMBER = 1
_ZIP_SIGNATURE = b"PK\x03\x04"
_UTF8_BOM = b"\xef\xbb\xbf"
_DELIMITERS = ",;\t|"
_SNIFF_BYTES = 64 * 1024
# Tried in order; cp1252 is what Excel on Windows writes for "CSV" by default.
_ENCODINGS = ("utf-8-sig", "cp1252")


@dataclass(frozen=True, slots=True)
class RecordRow:
    """One data row: its row number in the file (the header is row 1) and its cells."""

    row_number: int
    cells: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RecordTable:
    """A whole file, read: the header row and every non-empty data row."""

    file_format: ImportFileFormat
    headers: tuple[str, ...]
    rows: tuple[RecordRow, ...]

    def column(self, header: str) -> int:
        """The position of ``header`` among the columns."""
        return self.headers.index(header)


def detect_file_format(file: bytes) -> ImportFileFormat:
    """XLSX by its zip signature, JSON by its opening bracket; anything else is CSV text."""
    if file.startswith(_ZIP_SIGNATURE):
        return ImportFileFormat.XLSX
    if file.removeprefix(_UTF8_BOM).lstrip()[:1] in (b"[", b"{"):
        return ImportFileFormat.JSON
    return ImportFileFormat.CSV


def read_record_file(file: bytes) -> RecordTable:
    """Parse the whole file, or raise ``ImportFileError`` / ``TooManyRowsError``."""
    file_format = detect_file_format(file)
    readers = {
        ImportFileFormat.XLSX: _xlsx_rows,
        ImportFileFormat.JSON: _json_rows,
        ImportFileFormat.CSV: _csv_rows,
    }
    raw_rows = readers[file_format](file)
    headers: tuple[str, ...] | None = None
    rows: list[RecordRow] = []
    for row_number, cells in raw_rows:
        if headers is None:
            if any(cells):
                headers = _checked_headers(cells, row_number)
            continue
        if not any(cells):
            continue
        if len(cells) > len(headers) and any(cells[len(headers) :]):
            raise ImportFileError("cell_outside_columns", row=row_number, column=len(headers) + 1)
        rows.append(RecordRow(row_number, _fitted(cells, len(headers))))
        if len(rows) > MAX_IMPORT_ROWS:
            raise TooManyRowsError(f"more than {MAX_IMPORT_ROWS} rows")
    if headers is None:
        raise ImportFileError("no_header_row", row=HEADER_ROW_NUMBER)
    if not rows:
        raise ImportFileError("no_data_rows", row=HEADER_ROW_NUMBER + 1)
    return RecordTable(file_format, headers, tuple(rows))


def _checked_headers(cells: Sequence[str], row_number: int) -> tuple[str, ...]:
    last = max(index for index, cell in enumerate(cells) if cell)
    headers = tuple(cells[: last + 1])
    seen: set[str] = set()
    for index, header in enumerate(headers, start=1):
        if not header:
            raise ImportFileError("empty_header", row=row_number, column=index)
        if len(header) > MAX_HEADER_LENGTH:
            raise ImportFileError("header_too_long", row=row_number, column=index)
        if header.casefold() in seen:
            raise ImportFileError("duplicate_header", row=row_number, column=index)
        seen.add(header.casefold())
    return headers


def _fitted(cells: tuple[str, ...], width: int) -> tuple[str, ...]:
    """Short rows are padded: many exporters drop trailing empty cells."""
    return cells[:width] + ("",) * (width - len(cells))


def _decode(file: bytes) -> str:
    for encoding in _ENCODINGS:
        try:
            return file.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ImportFileError("unreadable_text")  # pragma: no cover - cp1252 decodes nearly anything


def _csv_rows(file: bytes) -> Iterator[tuple[int, tuple[str, ...]]]:
    text = _decode(file)
    if "\x00" in text:
        raise ImportFileError("not_a_text_file", row=HEADER_ROW_NUMBER)
    try:
        dialect: type[csv.Dialect] | csv.Dialect = csv.Sniffer().sniff(
            text[:_SNIFF_BYTES], delimiters=_DELIMITERS
        )
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text, newline=""), dialect, strict=True)
    row_number = 0
    try:
        for row_number, cells in enumerate(reader, start=1):
            yield row_number, tuple(cell.strip() for cell in cells)
    except csv.Error as error:
        raise ImportFileError("malformed_csv", row=row_number + 1) from error


def _xlsx_rows(file: bytes) -> Iterator[tuple[int, tuple[str, ...]]]:
    try:
        with warnings.catch_warnings():
            # openpyxl warns about styles and extensions it ignores; they do not affect values.
            warnings.simplefilter("ignore", UserWarning)
            workbook = load_workbook(io.BytesIO(file), read_only=True, data_only=True)
    except (InvalidFileException, zipfile.BadZipFile, KeyError, OSError, ValueError) as error:
        raise ImportFileError("unreadable_spreadsheet") from error
    try:
        sheet = workbook.worksheets[0]
        for row_number, values in enumerate(sheet.iter_rows(values_only=True), start=1):
            yield row_number, tuple(_cell_text(value) for value in values)
    finally:
        workbook.close()


def _json_rows(file: bytes) -> Iterator[tuple[int, tuple[str, ...]]]:
    try:
        document = json.loads(_decode(file), parse_float=Decimal)
    except json.JSONDecodeError as error:
        raise ImportFileError("malformed_json", row=error.lineno) from error
    records = document
    if isinstance(document, dict):
        lists = [value for value in document.values() if isinstance(value, list)]
        if len(lists) != 1:
            raise ImportFileError("no_record_list", row=HEADER_ROW_NUMBER)
        (records,) = lists
    if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
        raise ImportFileError("records_not_objects", row=HEADER_ROW_NUMBER)
    keys: dict[str, None] = {}
    for record in records:
        keys.update(dict.fromkeys(str(key).strip() for key in record))
    yield HEADER_ROW_NUMBER, tuple(keys)
    for number, record in enumerate(records, start=HEADER_ROW_NUMBER + 1):
        cleaned = {str(key).strip(): value for key, value in record.items()}
        for column, key in enumerate(keys, start=1):
            if isinstance(cleaned.get(key), dict | list):
                raise ImportFileError("nested_value", row=number, column=column)
        yield number, tuple(_cell_text(cleaned.get(key)) for key in keys)


def _cell_text(value: Any) -> str:  # noqa: ANN401 - openpyxl and JSON cells are untyped
    """A spreadsheet or JSON value as the text a CSV export of it would contain."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int | float | Decimal):
        # str() of a float is its shortest exact repr; Decimal keeps it from becoming 1e+16.
        return format(Decimal(str(value)), "f")
    return str(value).strip()
