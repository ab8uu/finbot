"""UC-07 step 3: proposing a mapping from the headers and first rows."""

from __future__ import annotations

from finbot.domain.enums import DateFormat, RecordField
from finbot.services.reconciliation.column_mapper import normalise_header, suggest_mapping

R = RecordField
DEMO_HEADERS = (
    "Transaction Date",
    "Narration",
    "Reference",
    "Counterparty",
    "Amount (PKR)",
    "Category",
)


def test_bracketed_units_and_punctuation_are_ignored() -> None:
    assert normalise_header(" Amount (PKR). ") == "amount"


def test_every_demo_column_is_proposed() -> None:
    mapping = suggest_mapping(DEMO_HEADERS, [("05/07/2025", "X", "R", "C", "1", "U")])

    assert dict(mapping.columns) == {
        R.DATE: "Transaction Date",
        R.DESCRIPTION: "Narration",
        R.REFERENCE: "Reference",
        R.COUNTERPARTY: "Counterparty",
        R.AMOUNT: "Amount (PKR)",
        R.CATEGORY: "Category",
    }


def test_roman_urdu_headers_are_recognised() -> None:
    mapping = suggest_mapping(("Tareekh", "Tafseel", "Raqam"), [])

    assert dict(mapping.columns) == {R.DATE: "Tareekh", R.DESCRIPTION: "Tafseel", R.AMOUNT: "Raqam"}


def test_urdu_headers_are_recognised() -> None:
    mapping = suggest_mapping(("تاریخ", "تفصیل", "رقم"), [])

    assert set(mapping.columns) == {R.DATE, R.DESCRIPTION, R.AMOUNT}


def test_a_slightly_misspelt_header_is_still_proposed() -> None:
    mapping = suggest_mapping(("Narations", "Date", "Amount"), [])

    assert mapping.column_of(R.DESCRIPTION) == "Narations"


def test_an_unrecognised_required_field_is_left_for_the_user() -> None:
    mapping = suggest_mapping(("When", "Narration", "Amount"), [])

    assert mapping.column_of(R.DATE) is None


def test_one_header_is_never_proposed_for_two_fields() -> None:
    mapping = suggest_mapping(("Transaction Date", "Transaction Type", "Amount"), [])

    assert (mapping.column_of(R.DATE), mapping.column_of(R.CATEGORY)) == (
        "Transaction Date",
        "Transaction Type",
    )


def test_the_date_layout_is_read_from_the_date_column() -> None:
    mapping = suggest_mapping(("Date", "Amount"), [("07/28/2025", "1"), ("08/28/2025", "1")])

    assert mapping.date_format is DateFormat.MONTH_DAY_YEAR


def test_an_ambiguous_date_layout_defaults_to_the_pakistani_one() -> None:
    mapping = suggest_mapping(("Date", "Amount"), [("05/07/2025", "1")])

    assert mapping.date_format is DateFormat.DAY_MONTH_YEAR
