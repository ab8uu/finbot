"""What a confirmed withholding certificate or invoice expects to see in the records.

FR-REC-01 reconciles more than salary. Each confirmed document becomes the
entries it expects (``ExpectedEntry``), plus the consistency warnings the
user confirmed anyway, which reconciliation reports as tax-field mismatches:

* a withholding certificate (s.164) expects one credit of the amount paid
  after tax, from the withholding agent, around the date of payment - or
  anywhere in the tax year when no date is printed. A credit of the full
  gross instead means the tax it certifies may not have been withheld.
* an invoice expects one payment of its total, to or from the seller (the
  user may have issued or received it), from a week before its date to
  ninety days after. A payment of only the value before sales tax means the
  sales tax it charges may not have been paid.

As for salary certificates, a value that is missing or unreadable is simply
absent, and what needs it is skipped rather than guessed.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from uuid import UUID

from finbot.domain.document_kinds import TAX_YEAR_FIRST_MONTH, kind_of
from finbot.domain.enums import DocumentType
from finbot.domain.field_values import ValueFormatError, parse_date, parse_money
from finbot.services.reconciliation.explanations import INVOICE_PREFIX, PAYMENT_PREFIX
from finbot.services.reconciliation.matching import CREDIT, EITHER, ExpectedEntry, entry_ref

PAYMENT_WINDOW = (timedelta(days=10), timedelta(days=20))
PAYMENT_USUAL = timedelta(days=3)
INVOICE_WINDOW = (timedelta(days=7), timedelta(days=90))
INVOICE_USUAL = timedelta(days=30)
_LAST_DAY_OF_TAX_YEAR = 30


@dataclass(frozen=True, slots=True)
class ConfirmedWarning:
    """A consistency rule the document breaks, which the user confirmed anyway."""

    field_name: str
    code: str
    value: str | None


@dataclass(frozen=True, slots=True)
class DocumentFigures:
    """A confirmed document other than a salary certificate, as reconciliation sees it."""

    document_id: UUID
    document_type: DocumentType
    tax_year: int
    party: str
    expected: tuple[ExpectedEntry, ...]
    warnings: tuple[ConfirmedWarning, ...]

    def entries(self) -> tuple[ExpectedEntry, ...]:
        """What the document expects the records to show."""
        return self.expected


def document_figures(
    document_type: DocumentType, document_id: UUID, tax_year: int, values: Mapping[str, str]
) -> DocumentFigures:
    """The entries and confirmed warnings of a withholding certificate or an invoice."""
    builders = {
        DocumentType.WITHHOLDING_CERTIFICATE: _withholding,
        DocumentType.INVOICE: _invoice,
    }
    party, entries = builders[document_type](document_id, tax_year, values)
    issues = kind_of(document_type).check_consistency(values, tax_year)
    warnings = tuple(
        ConfirmedWarning(name, issue.code, values.get(name))
        for name in sorted(issues)
        for issue in issues[name]
    )
    return DocumentFigures(document_id, document_type, tax_year, party, entries, warnings)


def _withholding(
    document_id: UUID, tax_year: int, values: Mapping[str, str]
) -> tuple[str, tuple[ExpectedEntry, ...]]:
    agent = values.get("withholding_agent_name", "")
    gross, tax = _money(values, "gross_amount"), _money(values, "tax_deducted")
    if gross is None:
        return agent, ()
    paid = gross - tax if tax is not None and tax <= gross else gross
    paid_on = _date(values, "payment_date")
    if paid_on is not None:
        period = f"{PAYMENT_PREFIX} {paid_on.isoformat()}"
        dates = (paid_on - PAYMENT_WINDOW[0], paid_on + PAYMENT_WINDOW[1])
        usual = (paid_on - PAYMENT_USUAL, paid_on + PAYMENT_USUAL)
    else:
        period, dates, usual = PAYMENT_PREFIX, _tax_year_span(tax_year), None
    alternates = {"gross_amount": gross} if tax else {}
    entry = ExpectedEntry(
        entry_ref(document_id, period),
        document_id,
        period,
        agent,
        paid,
        kind=DocumentType.WITHHOLDING_CERTIFICATE,
        direction=CREDIT,
        dates=dates,
        usual=usual,
        alternates=alternates,
    )
    return agent, (entry,)


def _invoice(
    document_id: UUID, tax_year: int, values: Mapping[str, str]
) -> tuple[str, tuple[ExpectedEntry, ...]]:
    seller = values.get("seller_name", "")
    total = _money(values, "total_amount")
    if total is None:
        return seller, ()
    number = values.get("invoice_number") or str(document_id)[:8]
    period = f"{INVOICE_PREFIX}{number}"
    issued = _date(values, "invoice_date")
    if issued is not None:
        dates = (issued - INVOICE_WINDOW[0], issued + INVOICE_WINDOW[1])
        usual = (issued, issued + INVOICE_USUAL)
    else:
        dates, usual = _tax_year_span(tax_year), None
    excluding, sales_tax = _money(values, "total_excl_tax"), _money(values, "total_sales_tax")
    alternates = {"total_excl_tax": excluding} if excluding is not None and sales_tax else {}
    entry = ExpectedEntry(
        entry_ref(document_id, period),
        document_id,
        period,
        seller,
        total,
        kind=DocumentType.INVOICE,
        direction=EITHER,
        dates=dates,
        usual=usual,
        alternates=alternates,
    )
    return seller, (entry,)


def _tax_year_span(tax_year: int) -> tuple[date, date]:
    return (
        date(tax_year - 1, TAX_YEAR_FIRST_MONTH, 1),
        date(tax_year, TAX_YEAR_FIRST_MONTH - 1, _LAST_DAY_OF_TAX_YEAR),
    )


def _money(values: Mapping[str, str], name: str) -> Decimal | None:
    text = values.get(name)
    if text is None:
        return None
    try:
        return parse_money(text)
    except (ValueFormatError, InvalidOperation):
        return None


def _date(values: Mapping[str, str], name: str) -> date | None:
    text = values.get(name)
    if text is None:
        return None
    try:
        return parse_date(text)
    except ValueError:
        return None
