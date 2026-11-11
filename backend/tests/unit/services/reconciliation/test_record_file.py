"""UC-07 steps 1-2 and E1.1: reading CSV and XLSX files into rows."""

from __future__ import annotations

import io
from datetime import date, datetime

import pytest
from openpyxl import Workbook

from finbot.domain.enums import ImportFileFormat
from finbot.domain.exceptions import ImportFileError, TooManyRowsError
from finbot.domain.models.transaction import MAX_IMPORT_ROWS
from finbot.services.reconciliation.record_file import detect_file_format, read_record_file
from tests.unit.services.reconciliation.builders import DEMO


def _xlsx(rows: list[list[object]]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_the_demo_statement_reads_every_row() -> None:
    table = read_record_file((DEMO / "transactions" / "bank_statement_ty2026.csv").read_bytes())

    assert (table.file_format, len(table.headers), len(table.rows)) == (ImportFileFormat.CSV, 6, 36)


def test_row_numbers_count_the_header_as_row_one() -> None:
    table = read_record_file(b"Date,Narration,Amount\n01/07/2025,A,1\n\n02/07/2025,B,2\n")

    assert [row.row_number for row in table.rows] == [2, 4]


def test_a_semicolon_separated_file_is_read() -> None:
    table = read_record_file(b"Date;Narration;Amount\n01/07/2025;Salary;100,50\n")

    assert table.rows[0].cells == ("01/07/2025", "Salary", "100,50")


def test_a_windows_encoded_file_is_read() -> None:
    table = read_record_file("Date,Narration,Amount\n01/07/2025,Café,1\n".encode("cp1252"))

    assert table.rows[0].cells[1] == "Café"


def test_urdu_text_in_utf8_with_a_byte_order_mark_is_read() -> None:
    table = read_record_file("تاریخ,تفصیل,رقم\n01/07/2025,تنخواہ,1\n".encode("utf-8-sig"))

    assert table.headers == ("تاریخ", "تفصیل", "رقم")


def test_short_rows_are_padded_to_the_header_width() -> None:
    table = read_record_file(b"Date,Narration,Amount,Reference\n01/07/2025,A,1\n")

    assert table.rows[0].cells == ("01/07/2025", "A", "1", "")


def test_a_value_outside_the_columns_names_its_row_and_column() -> None:
    with pytest.raises(ImportFileError) as raised:
        read_record_file(b"Date,Narration\n01/07/2025,A\n02/07/2025,B,extra\n")

    assert (raised.value.reason, raised.value.row, raised.value.column) == (
        "cell_outside_columns",
        3,
        3,
    )


def test_an_unterminated_quote_names_the_row() -> None:
    with pytest.raises(ImportFileError) as raised:
        read_record_file(b'Date,Narration\n01/07/2025,"unclosed\n')

    assert (raised.value.reason, raised.value.row) == ("malformed_csv", 2)


@pytest.mark.parametrize(
    ("content", "reason", "column"),
    [
        (b"Date,,Amount\n1,2,3\n", "empty_header", 2),
        (b"Date,Amount,date\n1,2,3\n", "duplicate_header", 3),
        (("D" * 101 + ",Amount\n1,2\n").encode(), "header_too_long", 1),
    ],
)
def test_a_bad_header_is_named_by_its_column(content: bytes, reason: str, column: int) -> None:
    with pytest.raises(ImportFileError) as raised:
        read_record_file(content)

    assert (raised.value.reason, raised.value.row, raised.value.column) == (reason, 1, column)


def test_a_header_without_rows_is_refused() -> None:
    with pytest.raises(ImportFileError, match="no_data_rows"):
        read_record_file(b"Date,Narration,Amount\n")


def test_an_empty_file_is_refused() -> None:
    with pytest.raises(ImportFileError, match="no_header_row"):
        read_record_file(b"\n\n")


def test_binary_content_is_not_read_as_text() -> None:
    with pytest.raises(ImportFileError, match="not_a_text_file"):
        read_record_file(b"Date\x00,Amount\n")


def test_more_than_fifty_thousand_rows_are_refused() -> None:
    content = b"Date,Amount\n" + b"01/07/2025,1\n" * (MAX_IMPORT_ROWS + 1)

    with pytest.raises(TooManyRowsError):
        read_record_file(content)


def test_exactly_fifty_thousand_rows_are_accepted() -> None:
    content = b"Date,Amount\n" + b"01/07/2025,1\n" * MAX_IMPORT_ROWS

    assert len(read_record_file(content).rows) == MAX_IMPORT_ROWS


def test_a_spreadsheet_is_recognised_by_its_signature() -> None:
    assert detect_file_format(_xlsx([["Date"]])) is ImportFileFormat.XLSX


def test_spreadsheet_cells_become_the_text_a_csv_would_hold() -> None:
    content = _xlsx(
        [
            ["Date", "Narration", "Amount"],
            [datetime(2025, 7, 28, 0, 0), "Salary", 261166.5],  # noqa: DTZ001 - a cell value
            [date(2025, 8, 28), None, 261166],
        ]
    )

    table = read_record_file(content)

    assert [row.cells for row in table.rows] == [
        ("2025-07-28", "Salary", "261166.5"),
        ("2025-08-28", "", "261166"),
    ]


def test_a_corrupt_spreadsheet_is_refused() -> None:
    with pytest.raises(ImportFileError, match="unreadable_spreadsheet"):
        read_record_file(b"PK\x03\x04 not really a zip")


# --- JSON ---------------------------------------------------------------------------------


def test_a_json_list_of_records_is_read_with_every_key_as_a_column() -> None:
    file = (
        b'[{"date": "2025-07-05", "narration": "ELECTRICITY", "amount": -14250.50},'
        b' {"date": "2025-07-28", "narration": "SALARY", "amount": 261166, "ref": "SAL-07"}]'
    )

    table = read_record_file(file)

    assert table.file_format is ImportFileFormat.JSON
    assert table.headers == ("date", "narration", "amount", "ref")
    assert [row.cells for row in table.rows] == [
        ("2025-07-05", "ELECTRICITY", "-14250.50", ""),
        ("2025-07-28", "SALARY", "261166", "SAL-07"),
    ]
    assert [row.row_number for row in table.rows] == [2, 3]


def test_a_json_object_holding_one_list_is_read() -> None:
    file = (
        b'\xef\xbb\xbf  {"account": "PK00", "transactions": [{"date": "2025-07-05", "amount": 1}]}'
    )

    assert read_record_file(file).headers == ("date", "amount")


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b'[{"date": "2025-07-05",', "malformed_json"),
        (b'{"a": [], "b": []}', "no_record_list"),
        (b"[1, 2]", "records_not_objects"),
        (b'[{"date": "2025-07-05", "amount": {"value": 1}}]', "nested_value"),
    ],
)
def test_a_json_file_that_is_not_a_list_of_flat_records_is_refused(
    content: bytes, reason: str
) -> None:
    with pytest.raises(ImportFileError) as refused:
        read_record_file(content)

    assert refused.value.reason == reason
