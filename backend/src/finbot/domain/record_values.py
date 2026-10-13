"""Reading the cells of an imported record file as dates and amounts (UC-07 step 5).

Record files are bank statements and ledgers, not certificates, so their
amounts are signed (a debit is negative) and their dates come in whatever
layout the bank chose. The user confirms that layout with the column mapping;
an ISO date (which is how a spreadsheet's own date cells arrive) is accepted
whatever layout was chosen. Amounts are Decimals, never floats (UC-07 Qualities).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import date
from decimal import Decimal, InvalidOperation

from finbot.domain.enums import DateFormat
from finbot.domain.field_values import MAX_TAX_YEAR, MIN_TAX_YEAR, ValueFormatError, western_digits

# NUMERIC(18,2): sixteen digits before the point.
MAX_ABSOLUTE_AMOUNT = Decimal("9999999999999999.99")
_PAISA = Decimal("0.01")
_TWO_DIGIT_YEAR_BASE = 2000
_TWO_DIGIT_YEAR_LIMIT = 100

_CURRENCY = re.compile(r"(?i)(rs\.?|pkr|روپے)")  # last: Urdu "rupees"
_DEBIT_CREDIT = re.compile(r"(?i)\s*(dr|cr)\.?$")
_AMOUNT = re.compile(r"\d+(\.\d{1,2})?")
_SEPARATORS = re.compile(r"[/\-.\s]+")
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_MINUS_SIGNS = ("-", chr(0x2212))  # hyphen-minus and the minus sign
_MONTHS = {
    name: number
    for number, names in enumerate(
        (
            ("jan", "january"),
            ("feb", "february"),
            ("mar", "march"),
            ("apr", "april"),
            ("may",),
            ("jun", "june"),
            ("jul", "july"),
            ("aug", "august"),
            ("sep", "sept", "september"),
            ("oct", "october"),
            ("nov", "november"),
            ("dec", "december"),
        ),
        start=1,
    )
    for name in names
}
# When more than one layout reads every sample, the Pakistani convention wins.
_DETECTION_ORDER = (
    DateFormat.DAY_MONTH_YEAR,
    DateFormat.YEAR_MONTH_DAY,
    DateFormat.DAY_MONTH_NAME_YEAR,
    DateFormat.MONTH_DAY_YEAR,
)


def parse_record_amount(raw: str) -> Decimal:
    """A signed amount: ``-14,250.00``, ``(14,250.00)``, ``14,250.00 Dr`` are all debits."""
    text = western_digits(raw).strip()
    negative = False
    marker = _DEBIT_CREDIT.search(text)
    if marker is not None:
        negative = marker.group(1).casefold() == "dr"
        text = text[: marker.start()]
    text = _CURRENCY.sub("", text).replace(",", "").replace(" ", "")
    if text.startswith("(") and text.endswith(")"):
        negative, text = True, text[1:-1]
    if text.startswith(_MINUS_SIGNS):
        negative, text = not negative, text[1:]
    if text.endswith("/-"):
        text = text[:-2]
    if not _AMOUNT.fullmatch(text):
        raise ValueFormatError("invalid_amount")
    try:
        amount = Decimal(text).quantize(_PAISA)
    except InvalidOperation as error:
        raise ValueFormatError("invalid_amount") from error
    if amount > MAX_ABSOLUTE_AMOUNT:
        raise ValueFormatError("amount_out_of_range")
    return -amount if negative else amount


def parse_record_date(raw: str, date_format: DateFormat) -> date:
    """A date in the chosen layout, or in ISO form; two-digit years mean 20xx."""
    text = western_digits(raw).strip()
    if _ISO_DATE.fullmatch(text):
        return _checked(*(int(part) for part in text.split("-")))
    parts = [part for part in _SEPARATORS.split(text) if part]
    expected_parts = 3
    if len(parts) != expected_parts:
        raise ValueFormatError("invalid_date")
    match date_format:
        case DateFormat.DAY_MONTH_YEAR:
            day, month, year = parts
        case DateFormat.MONTH_DAY_YEAR:
            month, day, year = parts
        case DateFormat.YEAR_MONTH_DAY:
            year, month, day = parts
        case DateFormat.DAY_MONTH_NAME_YEAR:
            day, month_name, year = parts
            month = str(_MONTHS.get(month_name.casefold(), 0))
    if not (day.isdigit() and month.isdigit() and year.isdigit()):
        raise ValueFormatError("invalid_date")
    return _checked(_full_year(year), int(month), int(day))


def detect_date_format(samples: Iterable[str]) -> DateFormat | None:
    """The first layout that reads every non-empty sample, or None if none does."""
    present = [sample for sample in samples if sample.strip()]
    if not present:
        return None
    for candidate in _DETECTION_ORDER:
        try:
            for sample in present:
                parse_record_date(sample, candidate)
        except ValueFormatError:
            continue
        return candidate
    return None


def _full_year(text: str) -> int:
    year = int(text)
    two_digit_length = 2
    if len(text) == two_digit_length and year < _TWO_DIGIT_YEAR_LIMIT:
        return _TWO_DIGIT_YEAR_BASE + year
    return year


def _checked(year: int, month: int, day: int) -> date:
    if not MIN_TAX_YEAR <= year <= MAX_TAX_YEAR:
        raise ValueFormatError("date_out_of_range")
    try:
        return date(year, month, day)
    except ValueError as error:
        raise ValueFormatError("invalid_date") from error
