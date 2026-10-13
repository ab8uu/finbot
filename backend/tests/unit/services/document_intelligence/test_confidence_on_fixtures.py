"""On the real demo scans, only the deliberately smudged total falls below review.

This is the demo's UC-06 moment: the user corrects one low-confidence field.
OCR itself reads the smudged total at full confidence, so it is the
legibility signal that must catch it.
"""

from __future__ import annotations

import pytest

from finbot.services.document_intelligence.confidence_scorer import legibility, score
from finbot.services.document_intelligence.field_extractor import extract_salary_certificate
from finbot.services.document_intelligence.page_renderer import detect_mime_type, render_pages
from tests.unit.services.document_intelligence.snapshots import (
    DEMO,
    ENGLISH,
    ROMAN_URDU,
    TAX_YEAR,
    URDU,
    snapshot,
)

THRESHOLD = 0.85
SCANS = {
    ENGLISH: "salary_certificate_en.pdf",
    URDU: "salary_certificate_ur.png",
    ROMAN_URDU: "salary_certificate_roman_ur.jpg",
}


def _confidences(language: str) -> dict[str, float]:
    data = (DEMO / "documents" / SCANS[language]).read_bytes()
    mime_type = detect_mime_type(data)
    assert mime_type is not None
    pages = render_pages(data, mime_type)
    confidences = {}
    for field in extract_salary_certificate(snapshot(language), TAX_YEAR):
        if field.box is None or field.page is None:
            continue
        confidences[field.spec.name] = score(
            recognition=field.recognition,
            location=field.location,
            legibility_factor=legibility(pages[field.page - 1], field.box),
        )
    return confidences


@pytest.mark.parametrize("language", [ENGLISH, ROMAN_URDU, URDU])
def test_the_smudged_total_needs_review(language: str) -> None:
    assert _confidences(language)["total_tax_deducted"] < THRESHOLD


@pytest.mark.parametrize("language", [ENGLISH, ROMAN_URDU])
def test_nothing_else_in_a_clean_latin_scan_needs_review(language: str) -> None:
    confidences = _confidences(language)

    below = sorted(name for name, value in confidences.items() if value < THRESHOLD)
    assert below == ["total_tax_deducted"]


def test_the_urdu_scan_flags_only_values_beside_misread_labels() -> None:
    confidences = _confidences(URDU)

    below = sorted(name for name, value in confidences.items() if value < THRESHOLD)
    assert below == ["designation", "employee_iban", "employer_name", "total_tax_deducted"]
