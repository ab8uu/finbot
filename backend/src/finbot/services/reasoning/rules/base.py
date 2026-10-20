"""What every tax rule is: a versioned, deterministic calculation that carries its own proof.

Brief rule 8 and R2: a tax figure comes only from a rule like these - Python
and ``Decimal``, never the language model. Each version lives in its own file
named for the tax year it applies to, and adding a year adds a file; an
existing year's file is never edited, so a past calculation can always be
reproduced exactly.

Every version carries a table of worked cases next to its code. A version
without cases cannot be constructed, and the registry runs every version's
cases before it may be used (UC-11 E3.3).

The salary rule covers one scenario: an individual whose salary is more than
75% of taxable income, who is therefore taxed on the salaried table (First
Schedule, Part I, Division I, clause (2)) plus any salaried surcharge
(section 4AB). Anything else is declined, never estimated (FR-TAX-04).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
ZERO = Decimal(0)
# Ten trillion rupees: beyond any real salary, so a larger figure is a typing error.
MAX_TAXABLE_INCOME = Decimal("10000000000000")


class RuleInputError(ValueError):
    """An input the rule cannot accept; ``field`` names it for the form (UC-11 E2.6)."""

    def __init__(self, field_name: str, code: str) -> None:
        """Keep the field so the client can show the error next to it, and a stable code."""
        super().__init__(f"{field_name}: {code}")
        self.field = field_name
        self.code = code


class UnsupportedScenarioError(ValueError):
    """The rule does not cover this case; the calculation must be declined (UC-11 E1.3)."""


@dataclass(frozen=True, slots=True)
class Slab:
    """One row of a rate table: above ``lower``, up to ``upper``, ``base`` plus ``rate``."""

    lower: Decimal
    upper: Decimal | None
    base: Decimal
    rate: Decimal


@dataclass(frozen=True, slots=True)
class SalaryTaxInputs:
    """What the user provides (UC-11 step 5); figures in rupees."""

    taxable_income: Decimal
    salary_exceeds_75_percent: bool
    tax_already_deducted: Decimal | None = None


@dataclass(frozen=True, slots=True)
class Step:
    """One line of working shown with the result (UC-11 step 7)."""

    description: str
    amount: Decimal


@dataclass(frozen=True, slots=True)
class RuleResult:
    """The liability, the working, and what remains once deductions are credited."""

    tax: Decimal
    steps: tuple[Step, ...]
    balance: Decimal | None = None


@dataclass(frozen=True, slots=True)
class WorkedCase:
    """An input and the figure the law gives for it, worked out by hand."""

    taxable_income: Decimal
    expected_tax: Decimal
    working: str


@dataclass(frozen=True, slots=True)
class SalaryTaxRule:
    """One tax year's version of the salary rule."""

    rule_id: str
    version: str
    tax_year: int
    effective_from: date
    effective_to: date
    # Knowledge-base provision versions this rule encodes; checked against retrieval.
    provisions: tuple[str, ...]
    slabs: tuple[Slab, ...]
    cases: tuple[WorkedCase, ...]
    surcharge_rate: Decimal = ZERO
    surcharge_threshold: Decimal = ZERO
    source: str = field(default="")

    def __post_init__(self) -> None:
        """A version without worked cases, or with a gapped table, does not load."""
        if not self.cases:
            raise ValueError(f"{self.rule_id} {self.version} has no worked cases")
        if self.slabs[0].lower != ZERO or self.slabs[-1].upper is not None:
            raise ValueError(
                f"{self.rule_id} {self.version}: the table must start at 0 and end open"
            )
        for below, above in zip(self.slabs, self.slabs[1:], strict=False):
            if below.upper != above.lower:
                raise ValueError(f"{self.rule_id} {self.version}: the table has a gap")

    def in_force_on(self, day: date) -> bool:
        """True when ``day`` lies in the tax year this version applies to."""
        return self.effective_from <= day <= self.effective_to

    def compute(self, inputs: SalaryTaxInputs) -> RuleResult:
        """The tax on ``inputs`` with every step shown; the same inputs give the same result."""
        income = checked_amount("taxable_income", inputs.taxable_income)
        if not inputs.salary_exceeds_75_percent:
            raise UnsupportedScenarioError(
                "the salaried table applies only when salary exceeds 75% of taxable income"
            )
        # The first row whose upper bound the income does not exceed: "exceeds X but does
        # not exceed Y" puts an income of exactly Y in the lower row.
        slab = next(s for s in self.slabs if s.upper is None or income <= s.upper)
        excess = max(income - slab.lower, ZERO)
        tax = _cents(slab.base + excess * slab.rate)
        steps = [
            Step(f"Taxable income ({self.tax_year})", income),
            Step(_slab_text(slab), slab.base),
            Step(
                f"{_percent(slab.rate)} of the amount above Rs. {_rupees(slab.lower)}",
                _cents(excess * slab.rate),
            ),
        ]
        if self.surcharge_rate and income > self.surcharge_threshold:
            surcharge = _cents(tax * self.surcharge_rate)
            steps.append(
                Step(
                    f"Surcharge: {_percent(self.surcharge_rate)} of the income tax (section 4AB)",
                    surcharge,
                )
            )
            tax = _cents(tax + surcharge)
        steps.append(Step("Income tax for the year", tax))
        balance = None
        if inputs.tax_already_deducted is not None:
            deducted = checked_amount("tax_already_deducted", inputs.tax_already_deducted)
            steps.append(Step("Less: tax already deducted (section 168 credit)", deducted))
            balance = _cents(tax - deducted)
            steps.append(Step("Payable" if balance >= ZERO else "Refundable", abs(balance)))
        return RuleResult(tax=tax, steps=tuple(steps), balance=balance)

    def failing_cases(self) -> list[tuple[WorkedCase, Decimal | str]]:
        """Every worked case whose result differs from what it expects, with what came out."""
        failures: list[tuple[WorkedCase, Decimal | str]] = []
        for case in self.cases:
            try:
                got: Decimal | str = self.compute(
                    SalaryTaxInputs(case.taxable_income, salary_exceeds_75_percent=True)
                ).tax
            except (ValueError, ArithmeticError) as error:
                got = type(error).__name__
            if got != case.expected_tax:
                failures.append((case, got))
        return failures


def checked_amount(field_name: str, value: Decimal) -> Decimal:
    """A rupee amount the rules accept: finite, not negative, believable, whole paisa."""
    if not value.is_finite():
        raise RuleInputError(field_name, "not_a_number")
    if value < ZERO:
        raise RuleInputError(field_name, "negative")
    if value > MAX_TAXABLE_INCOME:
        raise RuleInputError(field_name, "too_large")
    if value != value.quantize(CENT):
        raise RuleInputError(field_name, "too_many_decimals")
    return value


def _cents(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _rupees(value: Decimal) -> str:
    return f"{value:,.0f}"


def _percent(rate: Decimal) -> str:
    return f"{(rate * 100).normalize():f}%"


def _slab_text(slab: Slab) -> str:
    if slab.upper is None:
        return f"Slab above Rs. {_rupees(slab.lower)}: fixed amount"
    if slab.lower == ZERO:
        return f"Slab up to Rs. {_rupees(slab.upper)}: fixed amount"
    return f"Slab Rs. {_rupees(slab.lower)} to Rs. {_rupees(slab.upper)}: fixed amount"
