"""What a salary certificate contains and how its parts must agree.

A Pakistani salary certificate (section 149 of the Income Tax Ordinance)
names the employer and employee, then lists gross salary, tax deducted and
net pay for each month of the tax year (July to June) with annual totals.

The field list drives extraction and review, and the consistency rules are
the "validation rules" of UC-04 step 9. A failed consistency rule is a
WARNING: the certificate may genuinely be wrong, so the person confirms or
corrects it, rather than being blocked as they are by a malformed value.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from finbot.domain.enums import FieldProtection
from finbot.domain.field_values import IDENTIFIER_KINDS, ValueKind, parse_date, parse_money
from finbot.domain.models.extracted_field import IssueSeverity, ValidationIssue

TAX_YEAR_FIRST_MONTH = 7  # a Pakistani tax year runs July to June
MONTHS_IN_TAX_YEAR = 12

GROSS, TAX, NET = "gross_salary", "tax_deducted", "net_paid"
TOTAL_GROSS, TOTAL_TAX, TOTAL_NET = "total_gross_salary", "total_tax_deducted", "total_net_paid"
TAX_YEAR_FIELD, ISSUE_DATE = "tax_year", "issue_date"


@dataclass(frozen=True, slots=True)
class FieldSpec:
    """One field a document of some kind may contain."""

    name: str
    kind: ValueKind
    # A required field missing from the page is an error; an optional one is not.
    required: bool = True

    @property
    def protection(self) -> FieldProtection:
        """How the value is held at rest; decided by its kind, never per document."""
        if self.kind in IDENTIFIER_KINDS:
            return FieldProtection.IDENTIFIER
        if self.kind is ValueKind.NAME:
            return FieldProtection.ENCRYPTED
        return FieldProtection.PLAIN


HEADER_FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec("employer_name", ValueKind.TEXT),
    FieldSpec("employer_ntn", ValueKind.NTN),
    FieldSpec("employee_name", ValueKind.NAME),
    FieldSpec("employee_cnic", ValueKind.CNIC),
    FieldSpec("employee_ntn", ValueKind.NTN),
    FieldSpec("designation", ValueKind.TEXT),
    FieldSpec("employee_number", ValueKind.TEXT),
    FieldSpec("employee_iban", ValueKind.IBAN),
    FieldSpec(TAX_YEAR_FIELD, ValueKind.TAX_YEAR),
    FieldSpec(TOTAL_GROSS, ValueKind.MONEY),
    FieldSpec(TOTAL_TAX, ValueKind.MONEY),
    FieldSpec(TOTAL_NET, ValueKind.MONEY),
    FieldSpec(ISSUE_DATE, ValueKind.DATE),
)


def tax_year_periods(tax_year: int) -> tuple[str, ...]:
    """The twelve months of a tax year as ``YYYY-MM``, July of the previous year first."""
    periods = []
    for offset in range(MONTHS_IN_TAX_YEAR):
        month_index = TAX_YEAR_FIRST_MONTH - 1 + offset
        year = tax_year - 1 + month_index // MONTHS_IN_TAX_YEAR
        periods.append(f"{year:04d}-{month_index % MONTHS_IN_TAX_YEAR + 1:02d}")
    return tuple(periods)


def monthly_field(period: str, column: str) -> str:
    """The field name of one cell of the monthly table, e.g. ``monthly.2025-07.net_paid``."""
    return f"monthly.{period}.{column}"


def field_specs(tax_year: int) -> tuple[FieldSpec, ...]:
    """Every field of a certificate for ``tax_year``, header first, then the monthly table."""
    monthly = tuple(
        FieldSpec(monthly_field(period, column), ValueKind.MONEY)
        for period in tax_year_periods(tax_year)
        for column in (GROSS, TAX, NET)
    )
    return HEADER_FIELDS + monthly


def spec_for(field_name: str, tax_year: int) -> FieldSpec | None:
    """The spec of one field, or None if a certificate has no such field."""
    return next((spec for spec in field_specs(tax_year) if spec.name == field_name), None)


def _warning(code: str) -> ValidationIssue:
    return ValidationIssue(code, IssueSeverity.WARNING)


def check_consistency(
    values: Mapping[str, str], *, tax_year: int
) -> dict[str, tuple[ValidationIssue, ...]]:
    """Cross-field rules over the canonical values that parsed; field name -> warnings.

    A rule whose inputs are missing is skipped: a missing value already carries
    its own error, and a second warning about it would only be noise.
    """
    issues: dict[str, list[ValidationIssue]] = {}

    def flag(field_name: str, code: str) -> None:
        issues.setdefault(field_name, []).append(_warning(code))

    def money(field_name: str) -> Decimal | None:
        text = values.get(field_name)
        return parse_money(text) if text is not None else None

    periods = tax_year_periods(tax_year)
    for column, total_field in ((GROSS, TOTAL_GROSS), (TAX, TOTAL_TAX), (NET, TOTAL_NET)):
        monthly = [money(monthly_field(period, column)) for period in periods]
        total = money(total_field)
        known = [amount for amount in monthly if amount is not None]
        if total is not None and len(known) == len(periods) and sum(known) != total:
            flag(total_field, "monthly_sum_mismatch")

    for period in periods:
        gross, tax, net = (money(monthly_field(period, column)) for column in (GROSS, TAX, NET))
        if gross is not None and tax is not None and net is not None and gross - tax != net:
            flag(monthly_field(period, NET), "net_mismatch")

    gross, tax, net = money(TOTAL_GROSS), money(TOTAL_TAX), money(TOTAL_NET)
    if gross is not None and tax is not None and net is not None and gross - tax != net:
        flag(TOTAL_NET, "net_mismatch")

    stated_year = values.get(TAX_YEAR_FIELD)
    if stated_year is not None and int(stated_year) != tax_year:
        flag(TAX_YEAR_FIELD, "tax_year_mismatch")

    issued = values.get(ISSUE_DATE)
    if issued is not None and parse_date(issued) < date(tax_year - 1, TAX_YEAR_FIRST_MONTH, 1):
        flag(ISSUE_DATE, "date_before_tax_year")

    return {name: tuple(found) for name, found in issues.items()}
