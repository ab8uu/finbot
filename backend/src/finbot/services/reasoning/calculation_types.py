"""UC-11 steps 1, 4 and 6: the calculations FinBot offers, the inputs each needs, their checks.

One calculation type exists: income tax on salary for a salaried individual
(salary above 75% of taxable income). Each input names the confirmed salary
certificate field that can pre-fill it (A1.5); the user confirms or changes
the value before anything runs. Inputs are checked here, before a
calculation is queued, so a bad value is refused next to its field (E2.6)
rather than failing in the worker.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import StrEnum

from finbot.domain.salary_certificate import TOTAL_GROSS, TOTAL_TAX
from finbot.services.reasoning.rules.base import RuleInputError, SalaryTaxInputs, checked_amount

SALARY_TAX = "salary_tax"
TAXABLE_INCOME = "taxable_income"
SALARY_SHARE = "salary_exceeds_75_percent"
TAX_DEDUCTED = "tax_already_deducted"


class InputKind(StrEnum):
    """How the form asks for a value."""

    MONEY = "money"
    YES_NO = "yes_no"


@dataclass(frozen=True, slots=True)
class InputSpec:
    """One input a calculation needs (UC-11 step 4)."""

    name: str
    kind: InputKind
    required: bool
    label: str
    # The confirmed certificate field that pre-fills it (A1.5), if any.
    certificate_field: str | None = None


@dataclass(frozen=True, slots=True)
class CalculationType:
    """A calculation the user can choose (UC-11 step 1)."""

    rule_id: str
    title: str
    inputs: tuple[InputSpec, ...]
    # The knowledge-base topics whose provisions the rule applies (step 2).
    topics: tuple[str, ...]

    def retrieval_query(self, tax_year: int) -> str:
        """What retrieval searches for; generated here, so it holds no user text at all."""
        return f"{self.title} for tax year {tax_year}: the rates that apply and any surcharge"


SALARY_TAX_TYPE = CalculationType(
    rule_id=SALARY_TAX,
    title="Income tax on the salary of a salaried individual",
    inputs=(
        InputSpec(
            TAXABLE_INCOME,
            InputKind.MONEY,
            required=True,
            label="Taxable income for the tax year (Rs.)",
            certificate_field=TOTAL_GROSS,
        ),
        InputSpec(
            SALARY_SHARE,
            InputKind.YES_NO,
            required=True,
            label="Is your salary more than 75% of your taxable income?",
        ),
        InputSpec(
            TAX_DEDUCTED,
            InputKind.MONEY,
            required=False,
            label="Tax already deducted by your employer (Rs.)",
            certificate_field=TOTAL_TAX,
        ),
    ),
    topics=("salaried_individual_rates", "surcharge", "salary_income"),
)
CALCULATION_TYPES: Mapping[str, CalculationType] = {SALARY_TAX: SALARY_TAX_TYPE}


def checked_salary_inputs(
    taxable_income: Decimal, salary_exceeds_75_percent: bool, tax_already_deducted: Decimal | None
) -> SalaryTaxInputs:
    """The inputs as the rule takes them, or ``RuleInputError`` naming the bad field."""
    return SalaryTaxInputs(
        taxable_income=checked_amount(TAXABLE_INCOME, taxable_income),
        salary_exceeds_75_percent=salary_exceeds_75_percent,
        tax_already_deducted=None
        if tax_already_deducted is None
        else checked_amount(TAX_DEDUCTED, tax_already_deducted),
    )


def stored_inputs(inputs: SalaryTaxInputs) -> dict[str, str]:
    """The inputs as stored with the calculation, exactly reproducible (NFR-06)."""
    stored = {
        TAXABLE_INCOME: str(inputs.taxable_income),
        SALARY_SHARE: "yes" if inputs.salary_exceeds_75_percent else "no",
    }
    if inputs.tax_already_deducted is not None:
        stored[TAX_DEDUCTED] = str(inputs.tax_already_deducted)
    return stored


def inputs_from_stored(values: Mapping[str, str]) -> SalaryTaxInputs:
    """The stored inputs read back; ``RuleInputError`` if they were tampered with."""
    deducted = values.get(TAX_DEDUCTED)
    return checked_salary_inputs(
        _amount(TAXABLE_INCOME, values.get(TAXABLE_INCOME)),
        values.get(SALARY_SHARE) == "yes",
        None if deducted is None else _amount(TAX_DEDUCTED, deducted),
    )


def _amount(field_name: str, text: str | None) -> Decimal:
    if text is None:
        raise RuleInputError(field_name, "required")
    try:
        return Decimal(text)
    except InvalidOperation:
        raise RuleInputError(field_name, "not_a_number") from None
