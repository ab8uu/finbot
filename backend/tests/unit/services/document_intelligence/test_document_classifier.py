"""UC-04 step 6: only salary certificates are accepted in M2."""

from __future__ import annotations

import pytest

from finbot.domain.enums import DocumentType
from finbot.interfaces.ocr_engine import BoundingBox, OcrLine, OcrPage, OcrResult
from finbot.services.document_intelligence.document_classifier import classify
from tests.unit.services.document_intelligence.snapshots import (
    ENGLISH,
    ROMAN_URDU,
    URDU,
    snapshot,
)


def _document(*texts: str) -> OcrResult:
    lines = tuple(
        OcrLine(text, 0.99, BoundingBox(10, 40 * i, 500, 40 * i + 25))
        for i, text in enumerate(texts)
    )
    return OcrResult((OcrPage(1, 1000, 1400, lines),))


@pytest.mark.parametrize("language", [ENGLISH, URDU, ROMAN_URDU])
def test_the_demo_certificate_is_recognised_in_every_language(language: str) -> None:
    assert classify(snapshot(language)) is DocumentType.SALARY_CERTIFICATE


def test_a_bank_statement_is_not_a_salary_certificate() -> None:
    statement = _document("Account Statement", "SALARY CREDIT ZARNAB TEXTILE", "Balance")

    assert classify(statement) is None


def test_a_table_without_the_title_is_not_enough() -> None:
    assert classify(_document("Gross Salary (Rs.)", "Net Paid (Rs.)", "Invoice 42")) is None


def test_an_empty_document_is_unsupported() -> None:
    assert classify(OcrResult(())) is None
