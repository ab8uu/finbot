"""Proposing how a file's columns map onto the record fields (UC-07 step 3).

Each field has the header names Pakistani banks and ledgers commonly use for
it, in English, Roman Urdu and Urdu. A header is compared with those names
after folding case and punctuation, so "Amount (PKR)" and "AMOUNT" both read
as "amount". A field is proposed only when some header is a close match; a
required field nobody matches stays unmapped and the user must choose it
(E2.4). The proposal is never applied without the user confirming it.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from rapidfuzz import fuzz

from finbot.domain.enums import DateFormat, RecordField
from finbot.domain.models.transaction import ColumnMapping
from finbot.domain.record_values import detect_date_format

# The Pakistani convention, used when no sample date tells the layouts apart.
DEFAULT_DATE_FORMAT = DateFormat.DAY_MONTH_YEAR
# RapidFuzz ratio (0-100) at which a header counts as naming the field.
MIN_HEADER_SIMILARITY = 85
EXACT_HEADER_SCORE = 101  # beats any fuzzy ratio
DATE_SAMPLE_ROWS = 50

FIELD_HEADERS: Mapping[RecordField, tuple[str, ...]] = {
    RecordField.DATE: (
        "date", "transaction date", "txn date", "value date", "posting date", "booking date",
        "tareekh", "تاریخ",
    ),
    RecordField.DESCRIPTION: (
        "description", "narration", "particulars", "details", "transaction details",
        "remarks", "memo", "tafseel", "تفصیل",
    ),
    RecordField.AMOUNT: ("amount", "transaction amount", "value", "raqam", "رقم"),
    RecordField.CATEGORY: ("category", "type", "transaction type", "qism", "قسم"),
    RecordField.COUNTERPARTY: (
        "counterparty", "beneficiary", "payee", "payer", "party", "remitter", "naam", "نام",
    ),
    RecordField.REFERENCE: (
        "reference", "ref", "ref no", "reference number", "cheque no", "transaction id",
        "instrument no", "hawala", "حوالہ",
    ),
}  # fmt: skip

_BRACKETED = re.compile(r"\([^)]*\)")
_NOT_WORD = re.compile(r"[^\w\s]")


def normalise_header(header: str) -> str:
    """Lower-case, bracketed units such as "(PKR)" removed, punctuation and spacing folded."""
    text = _NOT_WORD.sub(" ", _BRACKETED.sub(" ", header.casefold()))
    return " ".join(text.split())


def suggest_mapping(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> ColumnMapping:
    """The best proposal for each field, each header used at most once.

    The date layout is guessed from the proposed date column's first rows.
    """
    candidates = sorted(
        (
            (-score, field.value, index, field)
            for field, names in FIELD_HEADERS.items()
            for index, header in enumerate(headers)
            if (score := _header_score(header, names)) >= MIN_HEADER_SIMILARITY
        ),
        key=lambda candidate: candidate[:3],
    )
    chosen: dict[RecordField, str] = {}
    used: set[int] = set()
    for _, _, index, field in candidates:
        if field not in chosen and index not in used:
            chosen[field] = headers[index]
            used.add(index)
    date_header = chosen.get(RecordField.DATE)
    samples = _column_cells(rows, headers.index(date_header)) if date_header else []
    return ColumnMapping(chosen, detect_date_format(samples) or DEFAULT_DATE_FORMAT)


def _column_cells(rows: Sequence[Sequence[str]], column: int) -> list[str]:
    return [row[column] for row in rows[:DATE_SAMPLE_ROWS] if column < len(row)]


def _header_score(header: str, names: Sequence[str]) -> float:
    normalised = normalise_header(header)
    if not normalised:
        return 0.0
    if normalised in names:
        return EXACT_HEADER_SCORE
    return max(fuzz.ratio(normalised, name) for name in names)
