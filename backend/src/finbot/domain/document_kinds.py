"""Every kind of document FinBot reads: what it contains and how its parts must agree.

FR-DOC-01 asks for PDF, scanned and structured financial and tax documents.
Each kind is described once here - its fields, the words that label them in
English, Roman Urdu and Urdu, an optional table, and its consistency rules -
and the extractor, the classifier, review and reconciliation all read the
description rather than knowing the kind. The salary certificate keeps its
own module (its table is the twelve months of a tax year) and is adapted to
the same shape here.

A field is ``required`` when a document of the kind always prints it; one
that is often absent (a buyer's NTN on a retail invoice) is optional, so a
missing optional field is not an error that blocks confirmation.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from finbot.domain import salary_certificate
from finbot.domain.enums import DocumentType
from finbot.domain.field_values import ValueKind, parse_date, parse_money
from finbot.domain.models.extracted_field import IssueSeverity, ValidationIssue
from finbot.domain.salary_certificate import FieldSpec

TAX_YEAR_FIRST_MONTH = 7
Issues = dict[str, tuple[ValidationIssue, ...]]
Checker = Callable[[Mapping[str, str], int], Issues]


@dataclass(frozen=True, slots=True)
class TableLayout:
    """A table of rows that repeat: an invoice's items, a statement's transactions."""

    prefix: str
    # Column -> its kind and the header wordings (English, Roman Urdu, Urdu).
    columns: Mapping[str, tuple[ValueKind, tuple[str, ...]]]
    max_rows: int
    # The row labelled total, if the table has one: column -> the header field it fills.
    totals: Mapping[str, str] = field(default_factory=dict)
    total_labels: tuple[str, ...] = ("total", "grand total", "kul", "کل", "میزان")
    # Lines that end the table but are the document's own fields, not the table's
    # (a statement's closing balance).
    end_labels: tuple[str, ...] = ()

    def row_field(self, row: int, column: str) -> str:
        """The field name of one cell, e.g. ``items.03.amount``; rows sort as numbers."""
        return f"{self.prefix}.{row:0{len(str(self.max_rows))}d}.{column}"

    def row_specs(self, rows: int) -> tuple[FieldSpec, ...]:
        """Every cell of the first ``rows`` rows."""
        return tuple(
            FieldSpec(self.row_field(row, column), kind, required=False)
            for row in range(1, rows + 1)
            for column, (kind, _) in self.columns.items()
        )


@dataclass(frozen=True, slots=True)
class DocumentKind:
    """One kind of document."""

    document_type: DocumentType
    # Words the document uses to call itself what it is.
    title_words: tuple[str, ...]
    header: tuple[FieldSpec, ...]
    # Field -> label wordings; a field with no label is read another way (letterhead).
    labels: Mapping[str, tuple[str, ...]]
    # The field the letterhead (first line of words) fills, if any.
    letterhead_field: str | None
    table: TableLayout | None
    checker: Checker
    # Labels, besides the title, a document must carry to be this kind...
    min_labels_found: int = 2
    # ...at least one of them from these, which tell it from the other kinds.
    signature_labels: tuple[str, ...] = ()

    def field_specs(self, tax_year: int) -> tuple[FieldSpec, ...]:
        """Every field a document of this kind can have."""
        if self.document_type is DocumentType.SALARY_CERTIFICATE:
            return salary_certificate.field_specs(tax_year)
        rows = self.table.row_specs(self.table.max_rows) if self.table is not None else ()
        return self.header + rows

    def spec_for(self, field_name: str, tax_year: int) -> FieldSpec | None:
        """The spec of one field, or None if the kind has no such field."""
        return next((s for s in self.field_specs(tax_year) if s.name == field_name), None)

    def check_consistency(self, values: Mapping[str, str], tax_year: int) -> Issues:
        """Cross-field rules over the canonical values that parsed; field -> warnings."""
        return self.checker(values, tax_year)


def _warn(issues: dict[str, list[ValidationIssue]], field_name: str, code: str) -> None:
    issues.setdefault(field_name, []).append(ValidationIssue(code, IssueSeverity.WARNING))


def _money(values: Mapping[str, str], name: str) -> Decimal | None:
    text = values.get(name)
    return parse_money(text) if text is not None else None


def _check_dates(
    issues: dict[str, list[ValidationIssue]], values: Mapping[str, str], tax_year: int
) -> None:
    stated = values.get("tax_year")
    if stated is not None and int(stated) != tax_year:
        _warn(issues, "tax_year", "tax_year_mismatch")
    start = date(tax_year - 1, TAX_YEAR_FIRST_MONTH, 1)
    end = date(tax_year, TAX_YEAR_FIRST_MONTH - 1, 30)
    for name in ("payment_date", "invoice_date"):
        text = values.get(name)
        if text is not None and not start <= parse_date(text) <= end:
            _warn(issues, name, "date_outside_tax_year")


# --- Salary certificate (UC-04's demo document; its own module) ------------------------


def _salary_checks(values: Mapping[str, str], tax_year: int) -> Issues:
    return salary_certificate.check_consistency(values, tax_year=tax_year)


SALARY_CERTIFICATE = DocumentKind(
    document_type=DocumentType.SALARY_CERTIFICATE,
    title_words=("certificate", "سرٹیفکیٹ"),
    header=salary_certificate.HEADER_FIELDS,
    labels={},
    letterhead_field="employer_name",
    table=None,
    checker=_salary_checks,
)


# --- Withholding tax certificate (s.164, other than salary) ------------------------------

WITHHOLDING_LABELS: dict[str, tuple[str, ...]] = {
    "withholding_agent_name": (
        "name of withholding agent",
        "withholding agent",
        "name of person deducting tax",
        "tax kaatne wale ka naam",
        "ودہولڈنگ ایجنٹ کا نام",
    ),
    "withholding_agent_ntn": (
        "ntn of withholding agent",
        "agent ntn",
        "withholding agent ntn",
        "ایجنٹ کا این ٹی این",
    ),
    "taxpayer_name": (
        "name of taxpayer",
        "taxpayer name",
        "name of person from whom tax deducted",
        "taxpayer ka naam",
        "ٹیکس دہندہ کا نام",
    ),
    "taxpayer_cnic": ("cnic", "cnic no", "taxpayer cnic", "شناختی کارڈ نمبر"),
    "taxpayer_ntn": ("ntn", "taxpayer ntn", "ٹیکس دہندہ کا این ٹی این"),
    "tax_year": ("tax year", "tax saal", "ٹیکس سال"),
    "section": ("section", "under section", "deducted under section", "dafa", "دفعہ"),
    "nature_of_payment": (
        "nature of payment",
        "nature of income",
        "adaigi ki qisam",
        "ادائیگی کی نوعیت",
    ),
    "payment_date": ("date of payment", "payment date", "adaigi ki tareekh", "تاریخ ادائیگی"),
    "gross_amount": (
        "gross amount",
        "amount paid",
        "gross amount paid",
        "kul raqam",
        "کل رقم",
    ),
    "tax_deducted": (
        "tax deducted",
        "amount of tax deducted",
        "income tax deducted",
        "kaata gaya tax",
        "منہا شدہ ٹیکس",
    ),
    "issue_date": ("date of issue", "issue date", "jaari karne ki tareekh", "تاریخ اجراء"),
}
WITHHOLDING_HEADER: tuple[FieldSpec, ...] = (
    FieldSpec("withholding_agent_name", ValueKind.TEXT),
    FieldSpec("withholding_agent_ntn", ValueKind.NTN),
    FieldSpec("taxpayer_name", ValueKind.NAME),
    FieldSpec("taxpayer_cnic", ValueKind.CNIC, required=False),
    FieldSpec("taxpayer_ntn", ValueKind.NTN, required=False),
    FieldSpec("tax_year", ValueKind.TAX_YEAR),
    FieldSpec("section", ValueKind.TEXT),
    FieldSpec("nature_of_payment", ValueKind.TEXT),
    FieldSpec("payment_date", ValueKind.DATE, required=False),
    FieldSpec("gross_amount", ValueKind.MONEY),
    FieldSpec("tax_deducted", ValueKind.MONEY),
    FieldSpec("issue_date", ValueKind.DATE, required=False),
)


def _withholding_checks(values: Mapping[str, str], tax_year: int) -> Issues:
    issues: dict[str, list[ValidationIssue]] = {}
    gross, tax = _money(values, "gross_amount"), _money(values, "tax_deducted")
    if gross is not None and tax is not None and tax > gross:
        _warn(issues, "tax_deducted", "tax_exceeds_gross")
    _check_dates(issues, values, tax_year)
    return {name: tuple(found) for name, found in issues.items()}


WITHHOLDING_CERTIFICATE = DocumentKind(
    document_type=DocumentType.WITHHOLDING_CERTIFICATE,
    title_words=("certificate", "withholding", "deduction", "سرٹیفکیٹ", "کٹوتی"),
    header=WITHHOLDING_HEADER,
    labels=WITHHOLDING_LABELS,
    letterhead_field=None,
    table=None,
    checker=_withholding_checks,
    min_labels_found=4,
    signature_labels=("withholding_agent_name", "nature_of_payment", "section"),
)


# --- Invoice (sales or purchase) -----------------------------------------------------------

INVOICE_LABELS: dict[str, tuple[str, ...]] = {
    "invoice_number": ("invoice no", "invoice number", "bill no", "invoice #", "انوائس نمبر"),
    "invoice_date": ("invoice date", "date", "bill date", "tareekh", "تاریخ"),
    "seller_ntn": ("seller ntn", "ntn", "supplier ntn", "فروخت کنندہ کا این ٹی این"),
    "seller_strn": (
        "strn",
        "sales tax registration no",
        "sales tax reg no",
        "سیلز ٹیکس رجسٹریشن نمبر",
    ),
    "buyer_name": ("buyer", "buyer name", "bill to", "customer", "khareedar", "خریدار"),
    "buyer_ntn": ("buyer ntn", "customer ntn", "خریدار کا این ٹی این"),
    "total_excl_tax": (
        "value excluding sales tax",
        "total excluding tax",
        "subtotal",
        "sub total",
        "بغیر ٹیکس کل",
    ),
    "total_sales_tax": ("sales tax", "total sales tax", "gst", "سیلز ٹیکس"),
    "total_amount": (
        "total amount",
        "grand total",
        "amount payable",
        "total including tax",
        "kul raqam",
        "کل رقم",
    ),
}
INVOICE_HEADER: tuple[FieldSpec, ...] = (
    FieldSpec("seller_name", ValueKind.TEXT),
    FieldSpec("invoice_number", ValueKind.TEXT),
    FieldSpec("invoice_date", ValueKind.DATE),
    FieldSpec("seller_ntn", ValueKind.NTN, required=False),
    FieldSpec("seller_strn", ValueKind.TEXT, required=False),
    FieldSpec("buyer_name", ValueKind.NAME, required=False),
    FieldSpec("buyer_ntn", ValueKind.NTN, required=False),
    FieldSpec("total_excl_tax", ValueKind.MONEY, required=False),
    FieldSpec("total_sales_tax", ValueKind.MONEY, required=False),
    FieldSpec("total_amount", ValueKind.MONEY),
)
INVOICE_ITEMS = TableLayout(
    prefix="items",
    columns={
        "description": (ValueKind.TEXT, ("description", "item", "particulars", "tafseel", "تفصیل")),
        "quantity": (ValueKind.MONEY, ("qty", "quantity", "miqdar", "مقدار")),
        "unit_price": (ValueKind.MONEY, ("rate", "unit price", "price", "qeemat", "قیمت")),
        "amount": (ValueKind.MONEY, ("amount", "value", "raqam", "رقم")),
    },
    max_rows=40,
)


def _invoice_checks(values: Mapping[str, str], tax_year: int) -> Issues:
    issues: dict[str, list[ValidationIssue]] = {}
    items = INVOICE_ITEMS
    amounts: list[Decimal] = []
    for row in range(1, items.max_rows + 1):
        quantity = _money(values, items.row_field(row, "quantity"))
        price = _money(values, items.row_field(row, "unit_price"))
        amount = _money(values, items.row_field(row, "amount"))
        if amount is not None:
            amounts.append(amount)
        if (
            quantity is not None
            and price is not None
            and amount is not None
            and abs(quantity * price - amount) > Decimal("0.01")
        ):
            _warn(issues, items.row_field(row, "amount"), "amount_not_quantity_times_price")
    excl, tax, total = (
        _money(values, "total_excl_tax"),
        _money(values, "total_sales_tax"),
        _money(values, "total_amount"),
    )
    if amounts and excl is not None and sum(amounts) != excl:
        _warn(issues, "total_excl_tax", "items_sum_mismatch")
    if excl is not None and tax is not None and total is not None and excl + tax != total:
        _warn(issues, "total_amount", "total_mismatch")
    _check_dates(issues, values, tax_year)
    return {name: tuple(found) for name, found in issues.items()}


INVOICE = DocumentKind(
    document_type=DocumentType.INVOICE,
    title_words=("invoice", "bill", "انوائس", "بل"),
    header=INVOICE_HEADER,
    labels=INVOICE_LABELS,
    letterhead_field="seller_name",
    table=INVOICE_ITEMS,
    checker=_invoice_checks,
    signature_labels=("invoice_number",),
)


# --- Bank statement (scanned or PDF); its rows become transaction records (UC-07) ----------

STATEMENT_LABELS: dict[str, tuple[str, ...]] = {
    "account_title": ("account title", "account name", "account holder", "khata dar", "کھاتہ دار"),
    "account_number": ("account number", "account no", "iban", "a/c no", "اکاؤنٹ نمبر"),
    "statement_period": ("statement period", "period", "from", "muddat", "مدت"),
    "opening_balance": (
        "opening balance",
        "balance brought forward",
        "ibtidai balance",
        "ابتدائی بیلنس",
    ),
    "closing_balance": (
        "closing balance",
        "balance carried forward",
        "akhri balance",
        "اختتامی بیلنس",
    ),
}
STATEMENT_HEADER: tuple[FieldSpec, ...] = (
    FieldSpec("bank_name", ValueKind.TEXT),
    FieldSpec("account_title", ValueKind.NAME, required=False),
    FieldSpec("account_number", ValueKind.IBAN, required=False),
    FieldSpec("statement_period", ValueKind.TEXT, required=False),
    FieldSpec("opening_balance", ValueKind.MONEY, required=False),
    FieldSpec("closing_balance", ValueKind.MONEY, required=False),
)
STATEMENT_TRANSACTIONS = TableLayout(
    prefix="transactions",
    columns={
        "date": (
            ValueKind.DATE,
            ("date", "txn date", "transaction date", "value date", "tareekh", "تاریخ"),
        ),
        # A narration names people and employers, so it is encrypted like a name.
        "description": (
            ValueKind.NAME,
            ("description", "narration", "particulars", "details", "tafseel", "تفصیل"),
        ),
        "debit": (
            ValueKind.MONEY,
            ("debit", "withdrawal", "withdrawals", "nikasi", "نکاسی", "ڈیبٹ"),
        ),
        "credit": (ValueKind.MONEY, ("credit", "deposit", "deposits", "jama", "جمع", "کریڈٹ")),
        "balance": (ValueKind.MONEY, ("balance", "baqaya", "بقایا", "بیلنس")),
    },
    max_rows=500,
    total_labels=("total", "کل"),
    end_labels=STATEMENT_LABELS["closing_balance"],
)


def _statement_checks(values: Mapping[str, str], tax_year: int) -> Issues:
    """Each balance must follow from the one before it and the row's movement."""
    del tax_year  # a statement may run across tax years
    issues: dict[str, list[ValidationIssue]] = {}
    rows = STATEMENT_TRANSACTIONS
    previous = _money(values, "opening_balance")
    for row in range(1, rows.max_rows + 1):
        balance = _money(values, rows.row_field(row, "balance"))
        if balance is None:
            if _money(values, rows.row_field(row, "debit")) is None and not values.get(
                rows.row_field(row, "date")
            ):
                break
            previous = None
            continue
        debit = _money(values, rows.row_field(row, "debit")) or Decimal(0)
        credit = _money(values, rows.row_field(row, "credit")) or Decimal(0)
        if previous is not None and previous - debit + credit != balance:
            _warn(issues, rows.row_field(row, "balance"), "balance_mismatch")
        previous = balance
    closing = _money(values, "closing_balance")
    if closing is not None and previous is not None and closing != previous:
        _warn(issues, "closing_balance", "balance_mismatch")
    return {name: tuple(found) for name, found in issues.items()}


BANK_STATEMENT = DocumentKind(
    document_type=DocumentType.BANK_STATEMENT,
    title_words=("statement", "اسٹیٹمنٹ", "گوشوارہ"),
    header=STATEMENT_HEADER,
    labels=STATEMENT_LABELS,
    letterhead_field="bank_name",
    table=STATEMENT_TRANSACTIONS,
    checker=_statement_checks,
    min_labels_found=1,
    signature_labels=("account_number", "opening_balance", "closing_balance", "account_title"),
)


KINDS: Mapping[DocumentType, DocumentKind] = {
    kind.document_type: kind
    for kind in (SALARY_CERTIFICATE, WITHHOLDING_CERTIFICATE, INVOICE, BANK_STATEMENT)
}


def kind_of(document_type: DocumentType) -> DocumentKind:
    """The description of a document type."""
    return KINDS[document_type]
