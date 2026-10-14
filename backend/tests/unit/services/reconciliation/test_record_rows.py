"""UC-07 steps 5-7, E3.5 and A2.7: each row is checked on its own."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from finbot.domain.enums import DateFormat, RecordField
from finbot.domain.models.transaction import ColumnMapping, RejectedRow
from finbot.services.reconciliation.record_file import RecordRow
from finbot.services.reconciliation.record_rows import (
    REASON_HEADER,
    ParsedRecord,
    rejected_rows_file,
    validate_rows,
)

R = RecordField
HEADERS = ("Date", "Narration", "Amount", "Category", "Counterparty", "Reference")
MAPPING = ColumnMapping(
    {
        R.DATE: "Date",
        R.DESCRIPTION: "Narration",
        R.AMOUNT: "Amount",
        R.CATEGORY: "Category",
        R.COUNTERPARTY: "Counterparty",
        R.REFERENCE: "Reference",
    },
    DateFormat.DAY_MONTH_YEAR,
)


def _row(*cells: str, number: int = 2) -> RecordRow:
    return RecordRow(number, (*cells, *("",) * (len(HEADERS) - len(cells))))


def test_a_valid_row_becomes_a_record() -> None:
    row = _row("28/07/2025", "Salary", "261,166.00", "Salary", "Zarnab", "SAL-1")

    verdicts = validate_rows(HEADERS, [row], MAPPING)

    assert verdicts.accepted == (
        ParsedRecord(
            2, date(2025, 7, 28), Decimal("261166.00"), "Salary", "Salary", "Zarnab", "SAL-1"
        ),
    )


def test_empty_optional_fields_are_absent() -> None:
    verdicts = validate_rows(HEADERS, [_row("28/07/2025", "ATM", "-25,000.00")], MAPPING)

    assert (verdicts.accepted[0].category, verdicts.accepted[0].reference) == (None, None)


@pytest.mark.parametrize(
    ("cells", "expected"),
    [
        (("31/02/2025", "X", "1"), RejectedRow(2, "invalid_date", R.DATE)),
        (("28/07/2025", "X", "twelve"), RejectedRow(2, "invalid_amount", R.AMOUNT)),
        (("", "X", "1"), RejectedRow(2, "required", R.DATE)),
        (("28/07/2025", "", "1"), RejectedRow(2, "required", R.DESCRIPTION)),
        (("28/07/2025", "X", "1", "C" * 65), RejectedRow(2, "too_long", R.CATEGORY)),
    ],
)
def test_a_bad_row_is_rejected_with_its_reason(
    cells: tuple[str, ...], expected: RejectedRow
) -> None:
    verdicts = validate_rows(HEADERS, [_row(*cells)], MAPPING)

    assert [rejection.rejected for rejection in verdicts.rejected] == [expected]


def test_one_bad_row_does_not_stop_the_others() -> None:
    rows = [
        _row("28/07/2025", "A", "1", number=2),
        _row("bad", "B", "2", number=3),
        _row("28/08/2025", "C", "3", number=4),
    ]

    verdicts = validate_rows(HEADERS, rows, MAPPING)

    assert ([p.row_number for p in verdicts.accepted], len(verdicts.rejected)) == ([2, 4], 1)


def test_the_rejected_rows_file_holds_the_rows_and_their_reasons() -> None:
    verdicts = validate_rows(HEADERS, [_row("bad", "Salary", "1", number=7)], MAPPING)

    content = rejected_rows_file(HEADERS, verdicts.rejected).decode("utf-8-sig").splitlines()

    assert content == [
        ",".join((*HEADERS, "Original row", REASON_HEADER)),
        "bad,Salary,1,,,,7,date: invalid_date",
    ]
