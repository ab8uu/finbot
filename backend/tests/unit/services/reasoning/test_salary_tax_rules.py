"""The salary rules: worked cases, slab boundaries, properties, and what they refuse."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from finbot.services.reasoning.rules.base import (
    MAX_TAXABLE_INCOME,
    RuleInputError,
    SalaryTaxInputs,
    SalaryTaxRule,
    Slab,
    UnsupportedScenarioError,
    WorkedCase,
)
from finbot.services.reasoning.rules.salary_tax_ty2026_v1 import RULE as TY2026
from finbot.services.reasoning.rules.salary_tax_ty2027_v1 import RULE as TY2027

MANIFEST = Path(__file__).resolve().parents[3] / "fixtures" / "demo" / "manifest.json"
RULES = (TY2026, TY2027)
incomes = st.decimals(
    min_value=0, max_value=50_000_000, places=2, allow_nan=False, allow_infinity=False
)


def _tax(rule: SalaryTaxRule, income: Decimal) -> Decimal:
    return rule.compute(SalaryTaxInputs(income, salary_exceeds_75_percent=True)).tax


@pytest.mark.parametrize("rule", RULES, ids=lambda r: r.version)
def test_every_worked_case_passes(rule: SalaryTaxRule) -> None:
    assert rule.failing_cases() == []


def test_the_demo_salary_gives_the_oracles_figures() -> None:
    expected = json.loads(MANIFEST.read_text("utf-8"))["calculation"]["expected"]
    oracle = {e["tax_year"]: Decimal(e["expected_tax"]) for e in expected}

    demo = Decimal(3_600_000)

    assert (_tax(TY2026, demo), _tax(TY2027, demo)) == (oracle[2026], oracle[2027])


@pytest.mark.parametrize("rule", RULES, ids=lambda r: r.version)
def test_each_slab_boundary_belongs_to_the_lower_slab_and_the_table_is_continuous(
    rule: SalaryTaxRule,
) -> None:
    for slab in rule.slabs[:-1]:
        assert slab.upper is not None
        at = _tax(rule, slab.upper)
        above = _tax(rule, slab.upper + Decimal("0.01"))
        assert at == (slab.base + (slab.upper - slab.lower) * slab.rate).quantize(Decimal("0.01"))
        assert Decimal(0) <= above - at <= Decimal("0.01")


@pytest.mark.parametrize("rule", RULES, ids=lambda r: r.version)
@given(income=incomes)
def test_the_same_inputs_always_give_the_same_result(rule: SalaryTaxRule, income: Decimal) -> None:
    assert rule.compute(SalaryTaxInputs(income, True)) == rule.compute(
        SalaryTaxInputs(income, True)
    )


@pytest.mark.parametrize("rule", RULES, ids=lambda r: r.version)
@given(lower=incomes, higher=incomes)
def test_more_income_never_means_less_tax(
    rule: SalaryTaxRule, lower: Decimal, higher: Decimal
) -> None:
    lower, higher = sorted((lower, higher))

    assert _tax(rule, lower) <= _tax(rule, higher)


@pytest.mark.parametrize("rule", RULES, ids=lambda r: r.version)
@given(income=incomes)
def test_tax_is_never_negative_nor_more_than_the_income(
    rule: SalaryTaxRule, income: Decimal
) -> None:
    assert Decimal(0) <= _tax(rule, income) <= income


@given(income=incomes)
def test_tax_year_2027_never_charges_more_than_tax_year_2026(income: Decimal) -> None:
    assert _tax(TY2027, income) <= _tax(TY2026, income)


@given(income=st.decimals(min_value=Decimal("10000000.01"), max_value=50_000_000, places=2))
def test_only_tax_year_2026_adds_the_salaried_surcharge_above_ten_million(
    income: Decimal,
) -> None:
    steps_2026 = [s.description for s in TY2026.compute(SalaryTaxInputs(income, True)).steps]
    steps_2027 = [s.description for s in TY2027.compute(SalaryTaxInputs(income, True)).steps]

    assert any("Surcharge" in s for s in steps_2026)
    assert not any("Surcharge" in s for s in steps_2027)


def test_the_steps_add_up_to_the_tax() -> None:
    result = TY2026.compute(SalaryTaxInputs(Decimal(12_000_000), True))
    amounts = {s.description: s.amount for s in result.steps}

    fixed = next(a for d, a in amounts.items() if d.startswith("Slab"))
    variable = next(a for d, a in amounts.items() if d.startswith("35%"))
    surcharge = next(a for d, a in amounts.items() if d.startswith("Surcharge"))

    assert fixed + variable + surcharge == result.tax == Decimal("3685290.00")


def test_tax_already_deducted_gives_the_balance_payable_or_refundable() -> None:
    payable = TY2027.compute(SalaryTaxInputs(Decimal(3_600_000), True, Decimal(400_000)))
    refund = TY2027.compute(SalaryTaxInputs(Decimal(3_600_000), True, Decimal(466_000)))

    assert payable.balance == Decimal("16000.00")
    assert refund.balance == Decimal("-50000.00")
    assert refund.steps[-1].description == "Refundable"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("taxable_income", Decimal(-1)),
        ("taxable_income", MAX_TAXABLE_INCOME + 1),
        ("taxable_income", Decimal("100.005")),
        ("taxable_income", Decimal("NaN")),
        ("tax_already_deducted", Decimal(-5)),
    ],
)
def test_impossible_inputs_are_refused_with_the_field_named(field: str, value: Decimal) -> None:
    income = value if field == "taxable_income" else Decimal(1_000_000)
    deducted = value if field == "tax_already_deducted" else None

    with pytest.raises(RuleInputError) as refused:
        TY2027.compute(SalaryTaxInputs(income, True, deducted))

    assert refused.value.field == field


def test_income_that_is_not_mainly_salary_is_declined_not_guessed() -> None:
    with pytest.raises(UnsupportedScenarioError):
        TY2027.compute(SalaryTaxInputs(Decimal(3_600_000), salary_exceeds_75_percent=False))


def test_each_version_applies_to_exactly_its_tax_year() -> None:
    assert TY2026.in_force_on(date(2026, 6, 30))
    assert not TY2026.in_force_on(date(2026, 7, 1))
    assert TY2027.in_force_on(date(2026, 7, 1))
    assert not TY2027.in_force_on(date(2027, 7, 1))


def _variant(**changes: object) -> SalaryTaxRule:
    values = {f: getattr(TY2027, f) for f in TY2027.__dataclass_fields__}
    values.update(changes)
    return SalaryTaxRule(**values)


def test_a_version_without_worked_cases_does_not_load() -> None:
    with pytest.raises(ValueError, match="no worked cases"):
        _variant(cases=())


@pytest.mark.parametrize(
    "slabs",
    [
        (Slab(Decimal(1), None, Decimal(0), Decimal(0)),),
        (Slab(Decimal(0), Decimal(10), Decimal(0), Decimal(0)),),
        (
            Slab(Decimal(0), Decimal(10), Decimal(0), Decimal(0)),
            Slab(Decimal(11), None, Decimal(0), Decimal("0.1")),
        ),
    ],
    ids=["starts-above-zero", "ends-closed", "gap"],
)
def test_a_table_with_a_hole_does_not_load(slabs: tuple[Slab, ...]) -> None:
    with pytest.raises(ValueError, match="table"):
        _variant(slabs=slabs)


def test_a_wrong_worked_case_is_reported_with_what_came_out() -> None:
    wrong = _variant(
        cases=(WorkedCase(Decimal(3_600_000), Decimal("466000.00"), "the tax year 2026 figure"),)
    )

    ((case, got),) = wrong.failing_cases()

    assert (case.expected_tax, got) == (Decimal("466000.00"), Decimal("416000.00"))


def test_a_worked_case_the_rule_cannot_even_compute_is_reported_as_failing() -> None:
    impossible = _variant(cases=(WorkedCase(Decimal(-1), Decimal(0), "a negative income"),))

    ((_, got),) = impossible.failing_cases()

    assert got == "RuleInputError"
