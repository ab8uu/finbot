"""The certificate's fields and the rules that tie them together (UC-04 step 9)."""

from __future__ import annotations

import pytest

from finbot.domain.enums import FieldProtection
from finbot.domain.models.extracted_field import IssueSeverity
from finbot.domain.salary_certificate import (
    GROSS,
    NET,
    TAX,
    check_consistency,
    field_specs,
    monthly_field,
    spec_for,
    tax_year_periods,
)

TAX_YEAR = 2026
MONTHLY = {"gross_salary": "300000.00", "tax_deducted": "38834.00", "net_paid": "261166.00"}


def _consistent_values() -> dict[str, str]:
    values = {
        monthly_field(period, column): amount
        for period in tax_year_periods(TAX_YEAR)
        for column, amount in MONTHLY.items()
    }
    june = tax_year_periods(TAX_YEAR)[-1]
    values[monthly_field(june, TAX)] = "38826.00"
    values[monthly_field(june, NET)] = "261174.00"
    values |= {
        "total_gross_salary": "3600000.00",
        "total_tax_deducted": "466000.00",
        "total_net_paid": "3134000.00",
        "tax_year": "2026",
        "issue_date": "2026-07-15",
    }
    return values


def test_tax_year_runs_july_to_june() -> None:
    periods = tax_year_periods(TAX_YEAR)

    assert (periods[0], periods[5], periods[6], periods[-1]) == (
        "2025-07",
        "2025-12",
        "2026-01",
        "2026-06",
    )


def test_a_certificate_has_header_fields_and_a_twelve_month_table() -> None:
    names = [spec.name for spec in field_specs(TAX_YEAR)]

    assert len(names) == 13 + 12 * 3
    assert len(set(names)) == len(names)


@pytest.mark.parametrize(
    ("field_name", "protection"),
    [
        ("employee_cnic", FieldProtection.IDENTIFIER),
        ("employee_ntn", FieldProtection.IDENTIFIER),
        ("employer_ntn", FieldProtection.IDENTIFIER),
        ("employee_iban", FieldProtection.IDENTIFIER),
        ("employee_name", FieldProtection.ENCRYPTED),
        ("employer_name", FieldProtection.PLAIN),
        ("total_tax_deducted", FieldProtection.PLAIN),
    ],
)
def test_protection_follows_the_kind_of_value(field_name: str, protection: FieldProtection) -> None:
    spec = spec_for(field_name, TAX_YEAR)

    assert spec is not None
    assert spec.protection is protection


def test_unknown_fields_have_no_spec() -> None:
    assert spec_for("favourite_colour", TAX_YEAR) is None


def test_the_demo_certificate_is_consistent() -> None:
    assert check_consistency(_consistent_values(), tax_year=TAX_YEAR) == {}


def test_a_misread_total_is_flagged_against_the_monthly_table() -> None:
    values = _consistent_values() | {"total_tax_deducted": "406000.00"}

    issues = check_consistency(values, tax_year=TAX_YEAR)

    assert [issue.code for issue in issues["total_tax_deducted"]] == ["monthly_sum_mismatch"]


def test_consistency_problems_are_warnings_not_errors() -> None:
    values = _consistent_values() | {"total_tax_deducted": "406000.00"}

    issues = check_consistency(values, tax_year=TAX_YEAR)

    assert all(i.severity is IssueSeverity.WARNING for found in issues.values() for i in found)


def test_gross_minus_tax_must_equal_net() -> None:
    values = _consistent_values() | {"total_net_paid": "3100000.00"}

    issues = check_consistency(values, tax_year=TAX_YEAR)

    assert "net_mismatch" in [issue.code for issue in issues["total_net_paid"]]


def test_a_monthly_row_must_add_up() -> None:
    row = monthly_field("2025-09", GROSS)
    values = _consistent_values() | {row: "310000.00", "total_gross_salary": "3610000.00"}

    issues = check_consistency(values, tax_year=TAX_YEAR)

    assert [i.code for i in issues[monthly_field("2025-09", NET)]] == ["net_mismatch"]


def test_the_stated_tax_year_must_match_the_selected_one() -> None:
    issues = check_consistency(_consistent_values() | {"tax_year": "2025"}, tax_year=TAX_YEAR)

    assert [i.code for i in issues["tax_year"]] == ["tax_year_mismatch"]


def test_a_certificate_cannot_be_issued_before_its_tax_year() -> None:
    values = _consistent_values() | {"issue_date": "2025-06-30"}

    issues = check_consistency(values, tax_year=TAX_YEAR)

    assert [i.code for i in issues["issue_date"]] == ["date_before_tax_year"]


def test_rules_with_missing_inputs_are_skipped() -> None:
    values = _consistent_values()
    del values[monthly_field("2025-11", TAX)]
    values["total_tax_deducted"] = "1.00"

    issues = check_consistency(values, tax_year=TAX_YEAR)

    assert "total_tax_deducted" not in issues
