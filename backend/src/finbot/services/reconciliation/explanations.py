from __future__ import annotations

import re
from dataclasses import dataclass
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
    return f"Rs {amount:,.2f}"


def month_name(period: str) -> str:
    year, month = (int(part) for part in period.split("-"))
    return date(year, month, 1).strftime("%B %Y")


def day(value: date) -> str:
    return value.strftime("%d %b %Y").lstrip("0")


@dataclass(frozen=True, slots=True)
class Wording:
    source: str
    subject: str
    certified: str
    occasion: str
    movement: str
    paired_with: str
    agree: str


_MONTH = re.compile(r"^\d{4}-\d{2}$")
_PAYMENT_ON = re.compile(r"^payment (\d{4}-\d{2}-\d{2})$")
INVOICE_PREFIX = "invoice "
PAYMENT_PREFIX = "payment"


def wording(period: str) -> Wording:
    if _MONTH.match(period):
        return Wording(
            "the certificate",
            "net pay",
            "the certified net pay",
            f"for {month_name(period)}",
            "credit",
            "that month",
            "the payer and the pay date agree",
        )
    if period.startswith(INVOICE_PREFIX):
        number = period.removeprefix(INVOICE_PREFIX)
        return Wording(
            "the invoice",
            "a total",
            "the invoice total",
            f"for invoice {number}",
            "payment",
            "that invoice",
            "the party and the date agree",
        )
    paid_on = _PAYMENT_ON.match(period)
    occasion = f"paid on {day(date.fromisoformat(paid_on.group(1)))}" if paid_on else "in the year"
    return Wording(
        "the withholding certificate",
        "a payment after tax",
        "the certified payment after tax",
        occasion,
        "credit",
        "that payment",
        "the payer and the date agree",
    )


def missing(period: str, expected: Decimal | None, window: tuple[date, date]) -> str | None:
    if expected is None:
        return None
    words = wording(period)
    return (
        f"{PREFIX} {words.source} lists {words.subject} of {money(expected)} {words.occasion},"
        f" but no matching {words.movement} was found between {day(window[0])} and"
        f" {day(window[1])}. {SUFFIX}"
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
    words = wording(period)
    credited = abs(credited)
    difference = credited - expected
    direction = "less" if difference < 0 else "more"
    return (
        f"{PREFIX} the {words.movement} of {money(credited)} on {day(credited_on)} is"
        f" {money(abs(difference))} {direction} than {words.certified} of {money(expected)}"
        f" {words.occasion}. The record was paired with {words.paired_with} by"
        f" {_METHOD_WORDS[method]} (score {score:.2f}): {words.agree}."
        f" {SUFFIX}"
    )


_ALTERNATE_MEANING = {
    "gross_amount": (
        "the gross amount before tax",
        "If no tax was withheld, the certificate's tax figure may be wrong.",
    ),
    "total_excl_tax": (
        "the value before sales tax",
        "The sales tax the invoice charges may not have been paid or charged.",
    ),
}


def alternate_paid(
    period: str,
    alternate: str,
    alternate_amount: Decimal,
    expected: Decimal,
    *,
    paid: Decimal,
    paid_on: date,
) -> str | None:
    meaning = _ALTERNATE_MEANING.get(alternate)
    if meaning is None:
        return None
    words = wording(period)
    return (
        f"{PREFIX} the {words.movement} of {money(abs(paid))} on {day(paid_on)} equals"
        f" {meaning[0]} on {words.source} ({money(alternate_amount)}), not {words.certified}"
        f" of {money(expected)} {words.occasion}. {meaning[1]} {SUFFIX}"
    )


_WARNING_TEXT = {
    "tax_exceeds_gross": "the certificate's tax deducted is more than the amount paid",
    "tax_year_mismatch": "the document's tax year differs from the one selected",
    "date_outside_tax_year": "the document's date falls outside the tax year",
    "amount_not_quantity_times_price": "an item's quantity times rate does not equal its amount",
    "items_sum_mismatch": "the invoice's items do not add up to its value before sales tax",
    "total_mismatch": "the invoice's value before sales tax plus sales tax is not its total",
}


def confirmed_warning(code: str) -> str | None:
    text = _WARNING_TEXT.get(code)
    if text is None:
        return None
    return f"{PREFIX} {text}; it was confirmed at review despite the warning. {SUFFIX}"


def duplicate(amount: Decimal, on: date, copies: int, same_reference: bool) -> str:
    reference = " with the same reference" if same_reference else ""
    return (
        f"{PREFIX} a record of {money(amount)} on {day(on)} appears {copies} times{reference};"
        f" it is expected once. {SUFFIX}"
    )


def totals_disagree(field_label: str, tax_year: int, first: Decimal, second: Decimal) -> str:
    return (
        f"{PREFIX} two confirmed certificates for tax year {tax_year} state different"
        f" {field_label}: {money(first)} and {money(second)}. {SUFFIX}"
    )


def total_not_sum(field_label: str, total: Decimal, monthly_sum: Decimal) -> str:
    return (
        f"{PREFIX} the certificate's {field_label} of {money(total)} does not equal the sum of"
        f" its monthly figures, {money(monthly_sum)}. {SUFFIX}"
    )


def unlisted_credit(amount: Decimal, on: date) -> str:
    return (
        f"{PREFIX} a credit of {money(amount)} on {day(on)} appears to come from the employer,"
        f" but no month on the certificate accounts for it. {SUFFIX}"
    )


def unusual_amount(amount: Decimal, on: date, typical: Decimal) -> str:
    return (
        f"{PREFIX} the credit of {money(amount)} on {day(on)} is far from this employer's"
        f" usual {money(typical)}. {SUFFIX}"
    )
