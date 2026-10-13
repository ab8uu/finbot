"""Canonical values: what OCR reads and what users type are held to one standard."""

from __future__ import annotations

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from finbot.domain.field_values import (
    ValueFormatError,
    ValueKind,
    last_four,
    normalize,
    parse_money,
    western_digits,
)

K = ValueKind


def _urdu_digits(text: str) -> str:
    """The same text with Extended Arabic-Indic digits, as Urdu documents print them."""
    return "".join(chr(0x06F0 + int(c)) if c.isdigit() else c for c in text)


@pytest.mark.parametrize(
    ("kind", "raw", "expected"),
    [
        (K.MONEY, "3,600,000", "3600000.00"),
        (K.MONEY, "Rs. 466,000/-", "466000.00"),
        (K.MONEY, "466,000/=", "466000.00"),
        (K.MONEY, "روپے 466,000", "466000.00"),  # Urdu "rupees"
        (K.MONEY, _urdu_digits("466,000"), "466000.00"),
        (K.MONEY, "38,834.5", "38834.50"),
        (K.DATE, "15-07-2026", "2026-07-15"),
        (K.DATE, "15/07/2026", "2026-07-15"),
        (K.DATE, "2026-07-15", "2026-07-15"),
        (K.TAX_YEAR, "2026", "2026"),
        (K.CNIC, "03520-7718492-5", "03520-7718492-5"),
        (K.CNIC, "0352077184925", "03520-7718492-5"),
        (K.NTN, "0718492-6", "0718492-6"),
        (K.NTN, "07184926", "0718492-6"),
        (K.IBAN, "pk00 zzzb 0000 0012 3456 7890", "PK00ZZZB0000001234567890"),
        (K.TEXT, "  Senior   Quality Analyst ", "Senior Quality Analyst"),
        (K.NAME, "Areeb Nawaz Khokhar", "Areeb Nawaz Khokhar"),
    ],
)
def test_valid_values_become_canonical(kind: ValueKind, raw: str, expected: str) -> None:
    assert normalize(kind, raw) == expected


@pytest.mark.parametrize(
    ("kind", "raw", "code"),
    [
        (K.MONEY, "   ", "missing"),
        (K.MONEY, "46b,000", "invalid_amount"),
        (K.MONEY, "-466,000", "invalid_amount"),
        (K.DATE, "31-02-2026", "invalid_date"),
        (K.TAX_YEAR, "1999", "invalid_tax_year"),
        (K.TAX_YEAR, "20266", "invalid_tax_year"),
        (K.CNIC, "03520-7718492", "invalid_cnic"),
        (K.NTN, "071849", "invalid_ntn"),
        (K.IBAN, "GB00ZZZB0000001234567890", "invalid_iban"),
        (K.TEXT, "x" * 151, "too_long"),
    ],
)
def test_invalid_values_are_refused_with_a_code(kind: ValueKind, raw: str, code: str) -> None:
    with pytest.raises(ValueFormatError) as raised:
        normalize(kind, raw)

    assert raised.value.code == code


def test_a_refused_value_is_not_repeated_in_the_error() -> None:
    with pytest.raises(ValueFormatError) as raised:
        normalize(K.CNIC, "03520-7718492")

    assert "7718492" not in str(raised.value)


def test_eastern_digits_read_as_ascii() -> None:
    arabic_indic = "".join(chr(0x0660 + digit) for digit in range(10))
    urdu = "".join(chr(0x06F0 + digit) for digit in range(10))

    assert western_digits(f"{arabic_indic} {urdu}") == "0123456789 0123456789"


def test_only_the_last_four_characters_are_displayable() -> None:
    assert last_four("03520-7718492-5") == "92-5"


@given(st.decimals(min_value=0, max_value=10**12, places=2, allow_nan=False))
def test_money_round_trips_exactly(amount: Decimal) -> None:
    printed = f"{amount:,.2f}"

    assert parse_money(normalize(K.MONEY, printed)) == amount


@given(st.text(alphabet="0123456789", min_size=13, max_size=13))
def test_cnic_normalisation_is_idempotent(digits: str) -> None:
    once = normalize(K.CNIC, digits)

    assert normalize(K.CNIC, once) == once
