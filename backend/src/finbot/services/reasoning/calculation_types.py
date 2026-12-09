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
    MONEY = "money"
    YES_NO = "yes_no"


@dataclass(frozen=True, slots=True)
class InputSpec:
    name: str
    kind: InputKind
    required: bool
    label: str
    certificate_field: str | None = None


@dataclass(frozen=True, slots=True)
class CalculationType:
    rule_id: str
    title: str
    inputs: tuple[InputSpec, ...]
    topics: tuple[str, ...]

    def retrieval_query(self, tax_year: int) -> str:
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
    return SalaryTaxInputs(
        taxable_income=checked_amount(TAXABLE_INCOME, taxable_income),
        salary_exceeds_75_percent=salary_exceeds_75_percent,
        tax_already_deducted=None
        if tax_already_deducted is None
        else checked_amount(TAX_DEDUCTED, tax_already_deducted),
    )


def stored_inputs(inputs: SalaryTaxInputs) -> dict[str, str]:
    stored = {
        TAXABLE_INCOME: str(inputs.taxable_income),
        SALARY_SHARE: "yes" if inputs.salary_exceeds_75_percent else "no",
    }
    if inputs.tax_already_deducted is not None:
        stored[TAX_DEDUCTED] = str(inputs.tax_already_deducted)
    return stored


def inputs_from_stored(values: Mapping[str, str]) -> SalaryTaxInputs:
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
