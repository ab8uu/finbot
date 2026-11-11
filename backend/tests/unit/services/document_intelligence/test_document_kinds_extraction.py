"""FR-DOC-01: withholding certificates and invoices are recognised and read.

The pages are laid out by hand the way OCR returns them: one line per label or
value, a value either after a colon or to the right on the same row.
"""

from __future__ import annotations

import pytest

from finbot.domain.document_kinds import INVOICE, WITHHOLDING_CERTIFICATE
from finbot.domain.enums import DocumentType
from finbot.domain.field_values import normalize
from finbot.interfaces.ocr_engine import BoundingBox, OcrLine, OcrPage, OcrResult
from finbot.services.document_intelligence.document_classifier import is_kind
from finbot.services.document_intelligence.field_extractor import RawField, extract_document

TAX_YEAR = 2026
Cell = tuple[str, float]  # text, left edge


def _page(*rows: tuple[Cell, ...]) -> OcrResult:
    lines = tuple(
        OcrLine(text, 0.98, BoundingBox(left, 60 * index, left + 280, 60 * index + 30))
        for index, row in enumerate(rows)
        for text, left in row
    )
    return OcrResult((OcrPage(1, 1240, 60 * len(rows) + 100, lines),))


def _labelled(label: str, value: str) -> tuple[Cell, ...]:
    return ((label, 40), (value, 420))


WITHHOLDING = {
    "EN": _page(
        (("CERTIFICATE OF COLLECTION OR DEDUCTION OF INCOME TAX", 40),),
        _labelled("Name of withholding agent", "Indus Logistics Pvt Ltd"),
        _labelled("NTN of withholding agent", "0765432-1"),
        _labelled("Name of taxpayer", "Ayesha Siddiqui"),
        _labelled("Taxpayer NTN", "0123456-7"),
        (("Tax Year: 2026", 40),),
        _labelled("Section", "153(1)(b)"),
        _labelled("Nature of payment", "Services"),
        _labelled("Date of payment", "15-12-2025"),
        _labelled("Gross amount paid", "Rs. 500,000"),
        _labelled("Tax deducted", "Rs. 50,000"),
    ),
    "ROMAN_UR": _page(
        (("INCOME TAX KATOTI CERTIFICATE", 40),),
        _labelled("Tax kaatne wale ka naam", "Indus Logistics Pvt Ltd"),
        _labelled("Agent NTN", "0765432-1"),
        _labelled("Taxpayer ka naam", "Ayesha Siddiqui"),
        _labelled("Tax saal", "2026"),
        _labelled("Dafa", "153(1)(b)"),
        _labelled("Adaigi ki qisam", "Services"),
        _labelled("Kul raqam", "500,000"),
        _labelled("Kaata gaya tax", "50,000"),
    ),
    "UR": _page(
        (("انکم ٹیکس کٹوتی سرٹیفکیٹ", 40),),
        _labelled("ودہولڈنگ ایجنٹ کا نام", "Indus Logistics Pvt Ltd"),
        _labelled("ایجنٹ کا این ٹی این", "0765432-1"),
        _labelled("ٹیکس دہندہ کا نام", "Ayesha Siddiqui"),
        _labelled("ٹیکس سال", "2026"),
        _labelled("دفعہ", "153(1)(b)"),
        _labelled("ادائیگی کی نوعیت", "Services"),
        _labelled("کل رقم", "500,000"),
        _labelled("منہا شدہ ٹیکس", "50,000"),
    ),
}

INVOICE_PAGE = _page(
    (("ZARNAB TEXTILE MILLS PVT LTD", 40),),
    (("SALES TAX INVOICE", 40),),
    _labelled("Invoice No", "INV-2026-0042"),
    _labelled("Invoice Date", "01-03-2026"),
    _labelled("STRN", "3277876123456"),
    _labelled("Buyer", "Ayesha Siddiqui"),
    (("Description", 40), ("Qty", 420), ("Rate", 720), ("Amount", 960)),
    (("Cotton fabric", 40), ("2", 420), ("1,500.00", 720), ("3,000.00", 960)),
    (("Thread spools", 40), ("4", 420), ("500.00", 720), ("2,000.00", 960)),
    (("Total", 40), ("5,000.00", 960)),
    _labelled("Subtotal", "5,000.00"),
    _labelled("Sales Tax", "900.00"),
    _labelled("Total Amount", "5,900.00"),
)


def _values(fields: tuple[RawField, ...]) -> dict[str, str]:
    return {
        f.spec.name: normalize(f.spec.kind, f.raw_text) for f in fields if f.raw_text is not None
    }


@pytest.mark.parametrize("language", list(WITHHOLDING))
def test_a_withholding_certificate_is_read_in_every_language(language: str) -> None:
    values = _values(extract_document(WITHHOLDING_CERTIFICATE, WITHHOLDING[language], TAX_YEAR))

    assert values["withholding_agent_ntn"] == "0765432-1"
    assert values["tax_year"] == "2026"
    assert values["section"] == "153(1)(b)"
    assert values["gross_amount"] == "500000.00"
    assert values["tax_deducted"] == "50000.00"


@pytest.mark.parametrize("language", list(WITHHOLDING))
def test_a_withholding_certificate_is_recognised_and_not_an_invoice(language: str) -> None:
    assert is_kind(DocumentType.WITHHOLDING_CERTIFICATE, WITHHOLDING[language])
    assert not is_kind(DocumentType.INVOICE, WITHHOLDING[language])
    assert not is_kind(DocumentType.SALARY_CERTIFICATE, WITHHOLDING[language])


def test_every_header_field_is_returned_even_when_not_found() -> None:
    names = [f.spec.name for f in extract_document(INVOICE, OcrResult(()), TAX_YEAR)]

    assert names == [spec.name for spec in INVOICE.header]


def test_an_invoice_is_read_with_its_items() -> None:
    values = _values(extract_document(INVOICE, INVOICE_PAGE, TAX_YEAR))

    assert values["seller_name"] == "ZARNAB TEXTILE MILLS PVT LTD"
    assert values["invoice_number"] == "INV-2026-0042"
    assert values["invoice_date"] == "2026-03-01"
    assert values["items.01.amount"] == "3000.00"
    assert values["items.02.unit_price"] == "500.00"
    assert "items.03.amount" not in values
    assert values["total_amount"] == "5900.00"
    assert INVOICE.check_consistency(values, TAX_YEAR) == {}


def test_an_invoice_is_recognised_and_not_a_certificate() -> None:
    assert is_kind(DocumentType.INVOICE, INVOICE_PAGE)
    assert not is_kind(DocumentType.WITHHOLDING_CERTIFICATE, INVOICE_PAGE)
