"""Field extraction on genuine OCR output of the demo certificate, in three languages."""

from __future__ import annotations

import pytest

from finbot.domain.field_values import ValueFormatError, normalize
from finbot.domain.salary_certificate import field_specs
from finbot.interfaces.ocr_engine import BoundingBox, OcrLine, OcrPage, OcrResult
from finbot.services.document_intelligence.field_extractor import (
    RawField,
    extract_salary_certificate,
)
from tests.unit.services.document_intelligence.snapshots import (
    ENGLISH,
    ROMAN_URDU,
    TAX_YEAR,
    URDU,
    expected_values,
    snapshot,
)

# Fields whose printed form legitimately differs from the manifest's spelling.
SPELLING_VARIES = {"employer_name", "employee_name", "designation"}


def _extracted(language: str) -> dict[str, RawField]:
    return {f.spec.name: f for f in extract_salary_certificate(snapshot(language), TAX_YEAR)}


def _canonical(field: RawField) -> str | None:
    if field.raw_text is None:
        return None
    try:
        return normalize(field.spec.kind, field.raw_text)
    except ValueFormatError:
        return None


def _wrong(language: str) -> list[str]:
    fields = _extracted(language)
    return [
        name
        for name, expected in expected_values().items()
        if name not in SPELLING_VARIES and _canonical(fields[name]) != expected
    ]


def test_every_field_is_returned_even_when_not_found() -> None:
    names = [f.spec.name for f in extract_salary_certificate(OcrResult(()), TAX_YEAR)]

    assert names == [spec.name for spec in field_specs(TAX_YEAR)]


@pytest.mark.parametrize("language", [ENGLISH, ROMAN_URDU])
def test_every_value_is_read_correctly_in_latin_script(language: str) -> None:
    assert _wrong(language) == []


def test_urdu_reads_every_identifier_and_amount() -> None:
    unreadable_in_this_scan = {"employer_ntn", "tax_year", "issue_date"}

    assert set(_wrong(URDU)) == unreadable_in_this_scan


def test_fields_the_scan_does_not_show_are_returned_empty() -> None:
    fields = _extracted(URDU)

    assert (fields["employer_ntn"].found, fields["employer_ntn"].recognition) == (False, 0.0)


@pytest.mark.parametrize("language", [ENGLISH, URDU, ROMAN_URDU])
def test_the_name_and_identifiers_are_read_raw_for_matching(language: str) -> None:
    fields = _extracted(language)

    assert fields["employee_cnic"].raw_text == "03520-7718492-5"
    assert fields["employee_name"].found


def test_an_inline_value_is_cut_from_its_label() -> None:
    assert _extracted(ENGLISH)["employer_ntn"].raw_text == "0912345-7"


def test_the_letterhead_is_the_employer() -> None:
    assert _extracted(ENGLISH)["employer_name"].raw_text == "ZARNAB TEXTILE MILLS (PRIVATE) LIMITED"


def test_each_value_remembers_where_it_was_read() -> None:
    total = _extracted(ENGLISH)["total_tax_deducted"]

    assert total.page == 1
    assert total.box is not None
    assert total.box.left > 600


def test_table_columns_follow_the_headers_in_right_to_left_text() -> None:
    fields = _extracted(URDU)

    assert (
        fields["monthly.2025-07.gross_salary"].raw_text,
        fields["monthly.2025-07.net_paid"].raw_text,
    ) == ("300,000", "261,166")


def _line(text: str, left: float, top: float, right: float) -> OcrLine:
    return OcrLine(text, 0.99, BoundingBox(left, top, right, top + 25))


def test_a_value_on_the_same_row_is_taken_whichever_side_it_is_on() -> None:
    page = OcrPage(
        1,
        1000,
        1400,
        (
            _line("Letterhead Ltd", 100, 10, 600),
            _line("Khokhar Areeb", 100, 100, 400),
            _line("Employee Name", 700, 100, 900),
        ),
    )

    fields = {f.spec.name: f for f in extract_salary_certificate(OcrResult((page,)), TAX_YEAR)}

    assert fields["employee_name"].raw_text == "Khokhar Areeb"


def test_a_label_with_nothing_beside_it_yields_no_value() -> None:
    page = OcrPage(1, 1000, 1400, (_line("Designation", 100, 100, 300),))

    fields = {f.spec.name: f for f in extract_salary_certificate(OcrResult((page,)), TAX_YEAR)}

    assert fields["designation"].found is False


def test_a_table_without_headers_is_not_read() -> None:
    page = OcrPage(1, 1000, 1400, (_line("300,000", 400, 700, 480),))

    fields = {f.spec.name: f for f in extract_salary_certificate(OcrResult((page,)), TAX_YEAR)}

    assert fields["monthly.2025-07.gross_salary"].found is False
