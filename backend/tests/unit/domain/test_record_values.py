"""Record cells: signed amounts as Decimals, dates in the layout the user confirmed."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from finbot.domain.enums import DateFormat
from finbot.domain.field_values import ValueFormatError
from finbot.domain.record_values import (
    MAX_ABSOLUTE_AMOUNT,
    detect_date_format,
    parse_record_amount,
    parse_record_date,
)

F = DateFormat


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("261,166.00", "261166.00"),
        ("-14,250.00", "-14250.00"),
        (chr(0x2212) + "14,250", "-14250.00"),  # the typographic minus sign
        ("(14,250.00)", "-14250.00"),
        ("14,250.00 Dr", "-14250.00"),
        ("261,166.00 CR", "261166.00"),
        ("Rs. 466,000/-", "466000.00"),
        ("PKR 1,000", "1000.00"),
        ("0", "0.00"),
        ("".join(chr(0x06F0 + int(c)) for c in "1250"), "1250.00"),  # Urdu digits
    ],
)
def test_amounts_in_the_shapes_banks_print_them(raw: str, expected: str) -> None:
    assert parse_record_amount(raw) == Decimal(expected)


@pytest.mark.parametrize("raw", ["", "abc", "12.345", "1,2,3.4.5", "--5", "5 Rs Dr Cr"])
def test_a_non_numeric_amount_is_refused(raw: str) -> None:
    with pytest.raises(ValueFormatError, match="invalid_amount"):
        parse_record_amount(raw)


def test_an_amount_too_large_to_store_is_refused() -> None:
    with pytest.raises(ValueFormatError, match="amount_out_of_range"):
        parse_record_amount(str(MAX_ABSOLUTE_AMOUNT + Decimal("0.01")))


@given(st.decimals(min_value=-MAX_ABSOLUTE_AMOUNT, max_value=MAX_ABSOLUTE_AMOUNT, places=2))
def test_any_storable_amount_reads_back_exactly(amount: Decimal) -> None:
    assert parse_record_amount(f"{amount:,.2f}") == amount


@pytest.mark.parametrize(
    ("raw", "date_format", "expected"),
    [
        ("28/07/2025", F.DAY_MONTH_YEAR, date(2025, 7, 28)),
        ("28-07-2025", F.DAY_MONTH_YEAR, date(2025, 7, 28)),
        ("28.07.25", F.DAY_MONTH_YEAR, date(2025, 7, 28)),
        ("07/28/2025", F.MONTH_DAY_YEAR, date(2025, 7, 28)),
        ("2025/07/28", F.YEAR_MONTH_DAY, date(2025, 7, 28)),
        ("28-Jul-2025", F.DAY_MONTH_NAME_YEAR, date(2025, 7, 28)),
        ("28 July 2025", F.DAY_MONTH_NAME_YEAR, date(2025, 7, 28)),
        ("2025-07-28", F.MONTH_DAY_YEAR, date(2025, 7, 28)),  # ISO, as spreadsheet cells give
    ],
)
def test_dates_in_the_confirmed_layout(raw: str, date_format: F, expected: date) -> None:
    assert parse_record_date(raw, date_format) == expected


@pytest.mark.parametrize(
    ("raw", "date_format"),
    [
        ("31/02/2026", F.DAY_MONTH_YEAR),
        ("28/07/2025", F.MONTH_DAY_YEAR),
        ("28-Jly-2025", F.DAY_MONTH_NAME_YEAR),
        ("July 2025", F.DAY_MONTH_YEAR),
        ("yesterday", F.DAY_MONTH_YEAR),
    ],
)
def test_an_unreadable_date_is_refused(raw: str, date_format: F) -> None:
    with pytest.raises(ValueFormatError, match="invalid_date"):
        parse_record_date(raw, date_format)


def test_a_date_outside_the_supported_years_is_refused() -> None:
    with pytest.raises(ValueFormatError, match="date_out_of_range"):
        parse_record_date("01/01/1999", F.DAY_MONTH_YEAR)


def test_ambiguous_dates_are_read_day_first() -> None:
    assert detect_date_format(["05/07/2025", "12/08/2025"]) is F.DAY_MONTH_YEAR


def test_a_day_above_twelve_settles_the_layout() -> None:
    assert detect_date_format(["07/05/2025", "07/28/2025"]) is F.MONTH_DAY_YEAR


def test_month_names_are_detected() -> None:
    assert detect_date_format(["28-Jul-2025", ""]) is F.DAY_MONTH_NAME_YEAR


def test_no_layout_is_proposed_when_none_reads_every_sample() -> None:
    assert detect_date_format(["28/07/2025", "not a date"]) is None
