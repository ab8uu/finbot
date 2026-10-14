"""Plain-language explanations of findings, built from the compared fields (FR-REC-05).

Every sentence here is a template filled with values the engine compared, so
an explanation can never state a figure that is not in the evidence beside it
(brief R2: no language model produces a number). The wording is neutral -
"potential discrepancy", "requires review" - because a finding is never a
determination (NFR-REL-06).

A template that lacks one of its facts returns None rather than guessing,
and the finding is then shown with its raw comparison, labelled unexplained
(UC-09 E1.3).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from finbot.domain.enums import MatchMethod

PREFIX = "Potential discrepancy:"
SUFFIX = "Requires review."
_METHOD_WORDS = {
    MatchMethod.EXACT: "exact matching",
    MatchMethod.FUZZY: "fuzzy name matching",
    MatchMethod.SEMANTIC: "semantic matching",
}


def money(amount: Decimal) -> str:
    """``Rs 261,166.00``; a negative amount keeps its sign."""
    return f"Rs {amount:,.2f}"


def month_name(period: str) -> str:
    """``2025-11`` as ``November 2025``."""
    year, month = (int(part) for part in period.split("-"))
    return date(year, month, 1).strftime("%B %Y")


def day(value: date) -> str:
    """``28 Mar 2026``."""
    return value.strftime("%d %b %Y").lstrip("0")


def missing(period: str, expected: Decimal | None, window: tuple[date, date]) -> str | None:
    """A certified month with no credit."""
    if expected is None:
        return None
    return (
        f"{PREFIX} the certificate lists net pay of {money(expected)} for {month_name(period)},"
        f" but no matching credit was found between {day(window[0])} and {day(window[1])}."
        f" {SUFFIX}"
    )


def inconsistent_amount(
    period: str,
    expected: Decimal,
    credited: Decimal,
    credited_on: date,
    *,
    method: MatchMethod,
    score: float,
) -> str:
    """A month paid, but not the certified amount; says how the record was paired."""
    difference = credited - expected
    direction = "less" if difference < 0 else "more"
    return (
        f"{PREFIX} the credit of {money(credited)} on {day(credited_on)} is"
        f" {money(abs(difference))} {direction} than the certified net pay of {money(expected)}"
        f" for {month_name(period)}. The record was paired with that month by"
        f" {_METHOD_WORDS[method]} (score {score:.2f}): the payer and the pay date agree."
        f" {SUFFIX}"
    )


def duplicate(amount: Decimal, on: date, copies: int, same_reference: bool) -> str:
    """The same credit recorded more than once."""
    reference = " with the same reference" if same_reference else ""
    return (
        f"{PREFIX} a record of {money(amount)} on {day(on)} appears {copies} times{reference};"
        f" it is expected once. {SUFFIX}"
    )


def totals_disagree(field_label: str, tax_year: int, first: Decimal, second: Decimal) -> str:
    """Two confirmed certificates for one tax year state different figures."""
    return (
        f"{PREFIX} two confirmed certificates for tax year {tax_year} state different"
        f" {field_label}: {money(first)} and {money(second)}. {SUFFIX}"
    )


def total_not_sum(field_label: str, total: Decimal, monthly_sum: Decimal) -> str:
    """A certificate's annual total is not the sum of its months."""
    return (
        f"{PREFIX} the certificate's {field_label} of {money(total)} does not equal the sum of"
        f" its monthly figures, {money(monthly_sum)}. {SUFFIX}"
    )


def unlisted_credit(amount: Decimal, on: date) -> str:
    """A credit from the employer that no certified month accounts for."""
    return (
        f"{PREFIX} a credit of {money(amount)} on {day(on)} appears to come from the employer,"
        f" but no month on the certificate accounts for it. {SUFFIX}"
    )


def unusual_amount(amount: Decimal, on: date, typical: Decimal) -> str:
    """A paired credit far from the employer's usual amount."""
    return (
        f"{PREFIX} the credit of {money(amount)} on {day(on)} is far from this employer's"
        f" usual {money(typical)}. {SUFFIX}"
    )
