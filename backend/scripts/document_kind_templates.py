"""HTML for the synthetic withholding certificates and invoices (FR-DOC-01).

Each is rendered in English, Urdu and Roman Urdu, with the same invented
values, so the tests can check every language reads the same. Identifiers
follow ``demo_fixture_data``'s rules: NTN- and CNIC-shaped numbers start with
``0``, which no province uses, so none can belong to a real person.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from html import escape

from scripts import demo_fixture_data as data

AGENT_NAME = "Indus Freight Services (Private) Limited"
AGENT_NTN = "0765432-1"
TAXPAYER_NAME = data.EMPLOYEE_NAME
SECTION = "153(1)(b)"
PAYMENT_DATE = "15-12-2025"
GROSS = Decimal("480000")
TAX = Decimal("28800")  # 6% under s.153(1)(b)

SELLER_NAME = "Ravi Office Supplies"
SELLER_NTN = "0834521-9"
SELLER_STRN = "0300987654321"
INVOICE_NUMBER = "ROS-2026-0193"
INVOICE_DATE = "04-03-2026"
ITEMS: tuple[tuple[str, int, Decimal], ...] = (
    ("A4 paper ream", 20, Decimal("1450")),
    ("Toner cartridge", 3, Decimal("8900")),
    ("Box files", 12, Decimal("350")),
)
SUBTOTAL = sum((quantity * price for _, quantity, price in ITEMS), Decimal(0))
SALES_TAX = SUBTOTAL * Decimal("0.18")
TOTAL = SUBTOTAL + SALES_TAX


@dataclass(frozen=True, slots=True)
class Words:
    """Every printed word of one language variant."""

    language: str
    direction: str
    labels: dict[str, str]
    title: str
    columns: tuple[str, str, str, str]
    total: str


WITHHOLDING_WORDS = {
    "en": Words(
        "EN", "ltr",
        {
            "withholding_agent_name": "Name of withholding agent",
            "withholding_agent_ntn": "NTN of withholding agent",
            "taxpayer_name": "Name of taxpayer",
            "taxpayer_ntn": "Taxpayer NTN",
            "tax_year": "Tax year",
            "section": "Deducted under section",
            "nature_of_payment": "Nature of payment",
            "payment_date": "Date of payment",
            "gross_amount": "Gross amount paid (Rs.)",
            "tax_deducted": "Tax deducted (Rs.)",
        },
        "CERTIFICATE OF DEDUCTION OF INCOME TAX", ("", "", "", ""), "",
    ),
    "roman_ur": Words(
        "ROMAN_UR", "ltr",
        {
            "withholding_agent_name": "Tax kaatne wale ka naam",
            "withholding_agent_ntn": "Agent NTN",
            "taxpayer_name": "Taxpayer ka naam",
            "taxpayer_ntn": "Taxpayer NTN",
            "tax_year": "Tax saal",
            "section": "Dafa",
            "nature_of_payment": "Adaigi ki qisam",
            "payment_date": "Adaigi ki tareekh",
            "gross_amount": "Kul raqam (Rs.)",
            "tax_deducted": "Kaata gaya tax (Rs.)",
        },
        "INCOME TAX KATOTI CERTIFICATE", ("", "", "", ""), "",
    ),
    "ur": Words(
        "UR", "rtl",
        {
            "withholding_agent_name": "ودہولڈنگ ایجنٹ کا نام",
            "withholding_agent_ntn": "ایجنٹ کا این ٹی این",
            "taxpayer_name": "ٹیکس دہندہ کا نام",
            "taxpayer_ntn": "ٹیکس دہندہ کا این ٹی این",
            "tax_year": "ٹیکس سال",
            "section": "دفعہ",
            "nature_of_payment": "ادائیگی کی نوعیت",
            "payment_date": "تاریخ ادائیگی",
            "gross_amount": "کل رقم",
            "tax_deducted": "منہا شدہ ٹیکس",
        },
        "انکم ٹیکس کٹوتی سرٹیفکیٹ", ("", "", "", ""), "",
    ),
}  # fmt: skip

INVOICE_WORDS = {
    "en": Words(
        "EN", "ltr",
        {
            "invoice_number": "Invoice No",
            "invoice_date": "Invoice Date",
            "seller_ntn": "Seller NTN",
            "seller_strn": "STRN",
            "buyer_name": "Buyer",
            "total_excl_tax": "Value excluding sales tax",
            "total_sales_tax": "Sales tax",
            "total_amount": "Total amount",
        },
        "SALES TAX INVOICE", ("Description", "Qty", "Rate", "Amount"), "Total",
    ),
    "roman_ur": Words(
        "ROMAN_UR", "ltr",
        {
            "invoice_number": "Invoice number",
            "invoice_date": "Tareekh",
            "seller_ntn": "Seller NTN",
            "seller_strn": "STRN",
            "buyer_name": "Khareedar",
            "total_excl_tax": "Subtotal",
            "total_sales_tax": "Sales tax",
            "total_amount": "Kul raqam",
        },
        "SALES TAX INVOICE", ("Tafseel", "Miqdar", "Qeemat", "Raqam"), "Kul",
    ),
    "ur": Words(
        "UR", "rtl",
        {
            "invoice_number": "انوائس نمبر",
            "invoice_date": "تاریخ",
            "seller_ntn": "فروخت کنندہ کا این ٹی این",
            "seller_strn": "سیلز ٹیکس رجسٹریشن نمبر",
            "buyer_name": "خریدار",
            "total_excl_tax": "بغیر ٹیکس کل",
            "total_sales_tax": "سیلز ٹیکس",
            "total_amount": "کل رقم",
        },
        "سیلز ٹیکس انوائس", ("تفصیل", "مقدار", "قیمت", "رقم"), "میزان",
    ),
}  # fmt: skip

_STYLE = """
* { box-sizing: border-box; }
body { margin: 0; background: #fff; color: #111;
  font-family: 'Noto Nastaliq Urdu', 'Segoe UI', 'Times New Roman', serif; }
.page { width: 1240px; min-height: 1754px; padding: 90px 100px; }
.head { text-align: center; border-bottom: 3px double #222; padding-bottom: 18px; }
.org { font-size: 34px; font-weight: 700; }
.address { font-size: 19px; margin-top: 6px; }
h1 { font-size: 30px; margin: 34px 0 26px; text-align: center; text-decoration: underline; }
table { width: 100%; border-collapse: collapse; font-size: 21px; }
.details td { padding: 10px 4px; }
.details td.k { width: 42%; font-weight: 700; }
.items { margin-top: 30px; }
.items th, .items td { border: 1px solid #333; padding: 9px 12px; }
.items th { background: #e9e9e9; }
.items td.n { text-align: right; }
.items tr.total td { font-weight: 700; }
.inline { font-size: 21px; margin: 14px 0; }
.foot { margin-top: 80px; font-size: 13px; color: #666; text-align: center; }
"""


def money(amount: Decimal) -> str:
    """Rupees as printed: grouped, two decimals."""
    return f"{amount:,.2f}"


def _value(field: str, text: str) -> str:
    return f'<bdi data-field="{field}">{escape(text)}</bdi>'


def _details(rows: list[tuple[str, str, str]], *, inline: bool = False) -> str:
    if inline:  # "Label: value" on one line, as many printed forms have it
        return "".join(
            f'<p class="inline"><b>{escape(label)}:</b> {_value(field, value)}</p>'
            for field, label, value in rows
        )
    body = "".join(
        f'<tr><td class="k">{escape(label)}</td><td>{_value(field, value)}</td></tr>'
        for field, label, value in rows
    )
    return f'<table class="details">{body}</table>'


def _page(words: Words, head: str, body: str) -> str:
    return (
        f'<!doctype html><html lang="{words.language.lower()}" dir="{words.direction}">'
        f"<head><meta charset='utf-8'><style>{_STYLE}</style></head><body><div class='page'>"
        f"{head}<h1>{escape(words.title)}</h1>{body}"
        "<div class='foot' dir='ltr'>Synthetic test document - FinBot P-26-S-01. Contains no real "
        "person's data.</div></div></body></html>"
    )


def withholding_values() -> dict[str, str]:
    """Field -> printed value of the withholding certificate."""
    return {
        "withholding_agent_name": AGENT_NAME,
        "withholding_agent_ntn": AGENT_NTN,
        "taxpayer_name": TAXPAYER_NAME,
        "taxpayer_ntn": data.EMPLOYEE_NTN,
        "tax_year": str(data.TAX_YEAR),
        "section": SECTION,
        "nature_of_payment": "Transport services",
        "payment_date": PAYMENT_DATE,
        "gross_amount": money(GROSS),
        "tax_deducted": money(TAX),
    }


def render_withholding_html(words: Words, *, inline: bool = False) -> str:
    """The withholding certificate in one language."""
    values = withholding_values()
    rows = [(field, label, values[field]) for field, label in words.labels.items()]
    head = "<div class='head'><div class='org'>Income Tax Ordinance, 2001 - Section 164</div></div>"
    return _page(words, head, _details(rows, inline=inline))


def invoice_values() -> dict[str, str]:
    """Field -> printed value of the invoice, items included."""
    values = {
        "seller_name": SELLER_NAME.upper(),
        "invoice_number": INVOICE_NUMBER,
        "invoice_date": INVOICE_DATE,
        "seller_ntn": SELLER_NTN,
        "seller_strn": SELLER_STRN,
        "buyer_name": TAXPAYER_NAME,
        "total_excl_tax": money(SUBTOTAL),
        "total_sales_tax": money(SALES_TAX),
        "total_amount": money(TOTAL),
    }
    for row, (description, quantity, price) in enumerate(ITEMS, start=1):
        values[f"items.{row:02d}.description"] = description
        values[f"items.{row:02d}.quantity"] = str(quantity)
        values[f"items.{row:02d}.unit_price"] = money(price)
        values[f"items.{row:02d}.amount"] = money(quantity * price)
    return values


def render_invoice_html(words: Words, *, inline: bool = False) -> str:
    """The invoice in one language."""
    values = invoice_values()
    head = (
        f"<div class='head'><div class='org'>{_value('seller_name', values['seller_name'])}</div>"
        "<div class='address' dir='ltr'>22 Mall Road, Lahore</div></div>"
    )
    header = [
        (field, words.labels[field], values[field])
        for field in ("invoice_number", "invoice_date", "seller_ntn", "seller_strn", "buyer_name")
    ]
    columns = "".join(f"<th>{escape(column)}</th>" for column in words.columns)
    rows = "".join(
        f"<tr><td>{_value(f'items.{row:02d}.description', description)}</td>"
        f'<td class="n">{_value(f"items.{row:02d}.quantity", str(quantity))}</td>'
        f'<td class="n">{_value(f"items.{row:02d}.unit_price", money(price))}</td>'
        f'<td class="n">{_value(f"items.{row:02d}.amount", money(quantity * price))}</td></tr>'
        for row, (description, quantity, price) in enumerate(ITEMS, start=1)
    )
    total = (
        f'<tr class="total"><td>{escape(words.total)}</td><td></td><td></td>'
        f'<td class="n">{money(SUBTOTAL)}</td></tr>'
    )
    totals = [
        (field, words.labels[field], values[field])
        for field in ("total_excl_tax", "total_sales_tax", "total_amount")
    ]
    body = (
        f"{_details(header, inline=inline)}"
        f"<table class='items'><tr>{columns}</tr>{rows}{total}</table><br>"
        f"{_details(totals, inline=inline)}"
    )
    return _page(words, head, body)


# --- Held out: other wordings, "Label: value" layout. Never used to tune the extractor. ---

HOLDOUT_WITHHOLDING_WORDS = {
    "en": Words(
        "EN", "ltr",
        {
            "withholding_agent_name": "Name of person deducting tax",
            "withholding_agent_ntn": "Withholding agent NTN",
            "taxpayer_name": "Name of person from whom tax deducted",
            "taxpayer_ntn": "NTN",
            "tax_year": "Tax Year",
            "section": "Under section",
            "nature_of_payment": "Nature of income",
            "payment_date": "Payment date",
            "gross_amount": "Amount paid",
            "tax_deducted": "Amount of tax deducted",
        },
        "WITHHOLDING TAX CERTIFICATE", ("", "", "", ""), "",
    ),
    "ur": Words(
        "UR", "rtl", dict(WITHHOLDING_WORDS["ur"].labels),
        "ودہولڈنگ ٹیکس سرٹیفکیٹ", ("", "", "", ""), "",
    ),
}  # fmt: skip

HOLDOUT_INVOICE_WORDS = {
    "en": Words(
        "EN", "ltr",
        {
            "invoice_number": "Bill No",
            "invoice_date": "Bill Date",
            "seller_ntn": "Supplier NTN",
            "seller_strn": "Sales Tax Reg No",
            "buyer_name": "Customer",
            "total_excl_tax": "Total excluding tax",
            "total_sales_tax": "GST",
            "total_amount": "Grand total",
        },
        "TAX INVOICE", ("Particulars", "Quantity", "Unit Price", "Value"), "Grand Total",
    ),
    "roman_ur": Words(
        "ROMAN_UR", "ltr",
        {
            "invoice_number": "Invoice #",
            "invoice_date": "Date",
            "seller_ntn": "NTN",
            "seller_strn": "STRN",
            "buyer_name": "Bill to",
            "total_excl_tax": "Sub total",
            "total_sales_tax": "Total sales tax",
            "total_amount": "Amount payable",
        },
        "BILL", ("Item", "Qty", "Price", "Amount"), "Total",
    ),
}  # fmt: skip

# --- Second held-out set, made after the first was used to find bugs. Scored once. ---

HOLDOUT2_WITHHOLDING_WORDS = {
    "roman_ur": Words(
        "ROMAN_UR", "ltr",
        {
            "withholding_agent_name": "Withholding agent",
            "withholding_agent_ntn": "Agent NTN",
            "taxpayer_name": "Taxpayer name",
            "taxpayer_ntn": "Taxpayer NTN",
            "tax_year": "Tax saal",
            "section": "Section",
            "nature_of_payment": "Nature of payment",
            "payment_date": "Adaigi ki tareekh",
            "gross_amount": "Gross amount",
            "tax_deducted": "Income tax deducted",
        },
        "TAX DEDUCTION CERTIFICATE", ("", "", "", ""), "",
    ),
}  # fmt: skip

HOLDOUT2_INVOICE_WORDS = {
    "ur": Words(
        "UR", "rtl",
        {
            "invoice_number": "انوائس نمبر",
            "invoice_date": "تاریخ",
            "seller_ntn": "این ٹی این",
            "seller_strn": "سیلز ٹیکس رجسٹریشن نمبر",
            "buyer_name": "خریدار",
            "total_excl_tax": "بغیر ٹیکس کل",
            "total_sales_tax": "سیلز ٹیکس",
            "total_amount": "کل رقم",
        },
        "انوائس", ("تفصیل", "مقدار", "قیمت", "رقم"), "کل",
    ),
    "en": Words(
        "EN", "ltr",
        {
            "invoice_number": "Invoice number",
            "invoice_date": "Date",
            "seller_ntn": "NTN",
            "seller_strn": "Sales tax registration no",
            "buyer_name": "Buyer name",
            "total_excl_tax": "Sub Total",
            "total_sales_tax": "Total sales tax",
            "total_amount": "Total including tax",
        },
        "INVOICE", ("Item", "Quantity", "Price", "Amount"), "Total",
    ),
}  # fmt: skip


# --- Bank statement -------------------------------------------------------------------

BANK_NAME = "MERIDIAN BANK LIMITED"
ACCOUNT_IBAN = data.EMPLOYEE_IBAN
OPENING_BALANCE = Decimal("84250.00")
# Each line: its date, narration, debit and credit.
STATEMENT_LINES: tuple[tuple[str, str, Decimal, Decimal], ...] = (
    ("02-07-2025", "ATM CASH WITHDRAWAL GULBERG", Decimal("20000"), Decimal(0)),
    ("05-07-2025", "ELECTRICITY BILL LESCO", Decimal("14250"), Decimal(0)),
    ("10-07-2025", "IBFT FROM AHMED RAZA", Decimal(0), Decimal("15000")),
    ("15-07-2025", "MOBILE TOPUP", Decimal("1000"), Decimal(0)),
    ("21-07-2025", "POS PURCHASE ALFATAH STORE", Decimal("8730.50"), Decimal(0)),
    ("28-07-2025", "SALARY CREDIT ZARNAB TEXTILE MILLS", Decimal(0), Decimal("261166")),
    ("30-07-2025", "WHT ON CASH WITHDRAWAL", Decimal("120"), Decimal(0)),
    ("02-08-2025", "SCHOOL FEE BEACONHOUSE", Decimal("32000"), Decimal(0)),
    ("06-08-2025", "GAS BILL SNGPL", Decimal("2310"), Decimal(0)),
    ("12-08-2025", "IBFT TO HINA TARIQ", Decimal("50000"), Decimal(0)),
    ("19-08-2025", "PROFIT CREDIT", Decimal(0), Decimal("412.75")),
    ("27-08-2025", "SALARY CREDIT ZARNAB TEXTILE MILLS", Decimal(0), Decimal("261166")),
)


def _balances() -> list[Decimal]:
    balance, out = OPENING_BALANCE, []
    for _, _, debit, credit in STATEMENT_LINES:
        balance = balance - debit + credit
        out.append(balance)
    return out


CLOSING_BALANCE = _balances()[-1]

STATEMENT_WORDS = {
    "en": Words(
        "EN", "ltr",
        {"account_title": "Account Title", "account_number": "IBAN",
         "statement_period": "Statement Period", "opening_balance": "Opening Balance",
         "closing_balance": "Closing Balance"},
        "ACCOUNT STATEMENT", ("Date", "Description", "Debit", "Credit"), "Balance",
    ),
    "roman_ur": Words(
        "ROMAN_UR", "ltr",
        {"account_title": "Khata dar", "account_number": "IBAN",
         "statement_period": "Muddat", "opening_balance": "Ibtidai balance",
         "closing_balance": "Akhri balance"},
        "ACCOUNT STATEMENT", ("Tareekh", "Tafseel", "Nikasi", "Jama"), "Baqaya",
    ),
    "ur": Words(
        "UR", "rtl",
        {"account_title": "کھاتہ دار", "account_number": "اکاؤنٹ نمبر",
         "statement_period": "مدت", "opening_balance": "ابتدائی بیلنس",
         "closing_balance": "اختتامی بیلنس"},
        "اکاؤنٹ اسٹیٹمنٹ", ("تاریخ", "تفصیل", "نکاسی", "جمع"), "بقایا",
    ),
}  # fmt: skip
# Held out: other wordings ("Withdrawal", "Deposit", "Particulars"); scored once.
HOLDOUT_STATEMENT_WORDS = {
    "en": Words(
        "EN", "ltr",
        {"account_title": "Account Name", "account_number": "Account No",
         "statement_period": "Period", "opening_balance": "Balance brought forward",
         "closing_balance": "Balance carried forward"},
        "STATEMENT OF ACCOUNT", ("Value Date", "Particulars", "Withdrawal", "Deposit"), "Balance",
    ),
}  # fmt: skip


def statement_values(lines: range | None = None) -> dict[str, str]:
    """Field -> printed value; ``lines`` picks which transactions (all by default)."""
    chosen = list(lines) if lines is not None else list(range(len(STATEMENT_LINES)))
    balances = _balances()
    values = {
        "bank_name": BANK_NAME,
        "account_title": TAXPAYER_NAME,
        "account_number": ACCOUNT_IBAN,
        "statement_period": "01-07-2025 to 31-08-2025",
        "opening_balance": money(OPENING_BALANCE),
        "closing_balance": money(CLOSING_BALANCE),
    }
    for row, index in enumerate(chosen, start=1):
        when, narration, debit, credit = STATEMENT_LINES[index]
        prefix = f"transactions.{row:03d}"
        values[f"{prefix}.date"] = when
        values[f"{prefix}.description"] = narration
        if debit:
            values[f"{prefix}.debit"] = money(debit)
        if credit:
            values[f"{prefix}.credit"] = money(credit)
        values[f"{prefix}.balance"] = money(balances[index])
    return values


def render_statement_html(
    words: Words, *, inline: bool = False, lines: range | None = None, page: int = 1, pages: int = 1
) -> str:
    """One page of the statement; a long statement is split over ``pages`` pages."""
    del inline  # a statement's header is always a label and value side by side
    chosen = list(lines) if lines is not None else list(range(len(STATEMENT_LINES)))
    balances = _balances()
    values = statement_values()
    head = (
        f"<div class='head'><div class='org'>{escape(BANK_NAME)}</div>"
        "<div class='address' dir='ltr'>Main Boulevard Branch, Lahore</div></div>"
    )
    header = ""
    if page == 1:
        header = _details([
            (field, words.labels[field], values[field])
            for field in ("account_title", "account_number", "statement_period", "opening_balance")
        ])  # fmt: skip
    columns = "".join(f"<th>{escape(column)}</th>" for column in (*words.columns, words.total))
    rows = "".join(
        f"<tr><td>{escape(when)}</td><td>{escape(narration)}</td>"
        f'<td class="n">{money(debit) if debit else ""}</td>'
        f'<td class="n">{money(credit) if credit else ""}</td>'
        f'<td class="n">{money(balances[index])}</td></tr>'
        for index in chosen
        for when, narration, debit, credit in (STATEMENT_LINES[index],)
    )
    closing = ""
    if page == pages:
        closing = _details([("closing_balance", words.labels["closing_balance"],
                             values["closing_balance"])])  # fmt: skip
    footer = f"<p class='inline' dir='ltr'>Page {page} of {pages}</p>"
    body = f"{header}<table class='items'><tr>{columns}</tr>{rows}</table><br>{closing}{footer}"
    return _page(words, head, body)
