from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum

MAX_TEXT_LENGTH = 150
MIN_TAX_YEAR = 2000
MAX_TAX_YEAR = 2100

_EASTERN_DIGITS = str.maketrans(
    "".join(chr(0x0660 + d) for d in range(10)) + "".join(chr(0x06F0 + d) for d in range(10)),
    "0123456789" * 2,
)
_CNIC_DIGITS = 13
_NTN_DIGITS = 8
_IBAN = re.compile(r"PK\d{2}[A-Z0-9]{4}\d{16}")
_MONEY = re.compile(r"\d+(\.\d{1,2})?")
_TAX_YEAR = re.compile(r"\d{4}")
_DATE_FORMATS = ("%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d")
_CURRENCY_MARKERS = re.compile(r"(?i)(rs\.?|pkr|روپے)")
_AMOUNT_SUFFIX = re.compile(r"/[-=]?$")
_PAISA = Decimal("0.01")


class ValueKind(StrEnum):
    TEXT = "TEXT"
    NAME = "NAME"
    CNIC = "CNIC"
    NTN = "NTN"
    IBAN = "IBAN"
    MONEY = "MONEY"
    DATE = "DATE"
    TAX_YEAR = "TAX_YEAR"


IDENTIFIER_KINDS = frozenset({ValueKind.CNIC, ValueKind.NTN, ValueKind.IBAN})


class ValueFormatError(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def western_digits(text: str) -> str:
    return text.translate(_EASTERN_DIGITS)


def normalize(kind: ValueKind, raw: str) -> str:
    text = " ".join(western_digits(raw).split())
    if not text:
        raise ValueFormatError("missing")
    return _NORMALIZERS[kind](text)


def parse_money(canonical: str) -> Decimal:
    return Decimal(canonical)


def parse_date(canonical: str) -> date:
    return date.fromisoformat(canonical)


def last_four(canonical: str) -> str:
    return canonical[-4:]


def _text(text: str) -> str:
    if len(text) > MAX_TEXT_LENGTH:
        raise ValueFormatError("too_long")
    return text


def _digits(text: str) -> str:
    return re.sub(r"[\s\-\u2013]", "", text)


def _cnic(text: str) -> str:
    digits = _digits(text)
    if not (digits.isdigit() and len(digits) == _CNIC_DIGITS):
        raise ValueFormatError("invalid_cnic")
    return f"{digits[:5]}-{digits[5:12]}-{digits[12]}"


def _ntn(text: str) -> str:
    digits = _digits(text)
    if not (digits.isdigit() and len(digits) == _NTN_DIGITS):
        raise ValueFormatError("invalid_ntn")
    return f"{digits[:7]}-{digits[7]}"


def _iban(text: str) -> str:
    compact = re.sub(r"\s", "", text).upper()
    if not _IBAN.fullmatch(compact):
        raise ValueFormatError("invalid_iban")
    return compact


def _money(text: str) -> str:
    compact = _CURRENCY_MARKERS.sub("", text).replace(",", "").replace(" ", "")
    compact = _AMOUNT_SUFFIX.sub("", compact)
    if not _MONEY.fullmatch(compact):
        raise ValueFormatError("invalid_amount")
    return str(Decimal(compact).quantize(_PAISA))


def _date(text: str) -> str:
    compact = text.replace(" ", "")
    for date_format in _DATE_FORMATS:
        try:
            return datetime.strptime(compact, date_format).date().isoformat()  # noqa: DTZ007
        except ValueError:
            continue
    raise ValueFormatError("invalid_date")


def _tax_year(text: str) -> str:
    compact = text.replace(" ", "")
    if not _TAX_YEAR.fullmatch(compact) or not MIN_TAX_YEAR <= int(compact) <= MAX_TAX_YEAR:
        raise ValueFormatError("invalid_tax_year")
    return compact


_NORMALIZERS = {
    ValueKind.TEXT: _text,
    ValueKind.NAME: _text,
    ValueKind.CNIC: _cnic,
    ValueKind.NTN: _ntn,
    ValueKind.IBAN: _iban,
    ValueKind.MONEY: _money,
    ValueKind.DATE: _date,
    ValueKind.TAX_YEAR: _tax_year,
}
