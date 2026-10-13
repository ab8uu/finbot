"""UC-04 steps 8-9: canonical values, format errors and consistency warnings."""

from __future__ import annotations

from finbot.domain.models.extracted_field import IssueSeverity
from finbot.domain.salary_certificate import spec_for
from finbot.services.document_intelligence.field_extractor import (
    RawField,
    extract_salary_certificate,
)
from finbot.services.document_intelligence.field_normalizer import check_fields, normalize_value
from tests.unit.services.document_intelligence.snapshots import ENGLISH, TAX_YEAR, URDU, snapshot


def _checked(language: str) -> dict[str, object]:
    raw = extract_salary_certificate(snapshot(language), TAX_YEAR)
    return {f.raw.spec.name: f for f in check_fields(raw, tax_year=TAX_YEAR)}


def test_the_english_certificate_has_no_issues() -> None:
    checked = _checked(ENGLISH)

    assert [name for name, field in checked.items() if field.issues] == []  # type: ignore[attr-defined]


def test_values_become_canonical() -> None:
    checked = _checked(ENGLISH)

    assert checked["total_tax_deducted"].canonical == "466000.00"  # type: ignore[attr-defined]
    assert checked["issue_date"].canonical == "2026-07-15"  # type: ignore[attr-defined]


def test_missing_fields_carry_an_error() -> None:
    checked = _checked(URDU)

    (issue,) = checked["employer_ntn"].issues  # type: ignore[attr-defined]
    assert (issue.code, issue.severity) == ("missing", IssueSeverity.ERROR)


def test_a_misread_total_is_caught_by_the_monthly_table() -> None:
    raw = list(extract_salary_certificate(snapshot(ENGLISH), TAX_YEAR))
    index = next(i for i, f in enumerate(raw) if f.spec.name == "total_tax_deducted")
    field = raw[index]
    raw[index] = RawField(field.spec, "406,000", field.recognition, field.location, 1, field.box)

    checked = {f.raw.spec.name: f for f in check_fields(raw, tax_year=TAX_YEAR)}

    assert [i.code for i in checked["total_tax_deducted"].issues] == ["monthly_sum_mismatch"]


def test_a_malformed_value_is_an_error_with_no_canonical_form() -> None:
    spec = spec_for("employee_cnic", TAX_YEAR)
    assert spec is not None

    canonical, issues = normalize_value(spec, "03520-77184")

    assert (canonical, [i.code for i in issues]) == (None, ["invalid_cnic"])
