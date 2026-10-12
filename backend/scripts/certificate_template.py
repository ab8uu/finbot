"""HTML template for the synthetic salary certificate, in three languages.

The certificate is rendered by a real browser engine (Chromium via Playwright)
because Urdu needs proper right-to-left shaping, which Pillow cannot do on
Windows without extra native libraries. Every value carries a ``data-field``
attribute so the generator can record where it was drawn - the ground truth
for UC-06's "show the value beside its source region".
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape

from scripts import demo_fixture_data as data


@dataclass(frozen=True, slots=True)
class CertificateLabels:
    """Every visible string that changes with the certificate's language."""

    language: str
    direction: str
    title: str
    subtitle: str
    tax_year: str
    employer_ntn: str
    employee_name: str
    cnic: str
    ntn: str
    designation: str
    employee_number: str
    iban: str
    month: str
    gross: str
    tax: str
    net: str
    total: str
    declaration: str
    issued_on: str
    signatory: str
    employer_name: str
    employee_name_value: str
    designation_value: str
    month_names: tuple[str, ...]


ENGLISH = CertificateLabels(
    language="EN", direction="ltr",
    title="SALARY AND TAX DEDUCTION CERTIFICATE",
    subtitle="(Income tax deducted under section 149 of the Income Tax Ordinance, 2001)",
    tax_year="Tax Year 2026 (01-07-2025 to 30-06-2026)",
    employer_ntn="Employer NTN", employee_name="Employee Name", cnic="CNIC", ntn="NTN",
    designation="Designation", employee_number="Employee No.", iban="Salary Account (IBAN)",
    month="Month", gross="Gross Salary (Rs.)", tax="Income Tax Deducted (Rs.)",
    net="Net Paid (Rs.)", total="Total",
    declaration="Certified that the tax shown above was deducted from salary and "
    "deposited in the Government Treasury.",
    issued_on="Date of issue", signatory="Authorised Signatory, Finance Department",
    employer_name=data.EMPLOYER_NAME.upper(), employee_name_value=data.EMPLOYEE_NAME,
    designation_value=data.EMPLOYEE_DESIGNATION, month_names=data.MONTH_NAMES_EN,
)  # fmt: skip

URDU = CertificateLabels(
    language="UR", direction="rtl",
    title="تنخواہ اور ٹیکس کٹوتی سرٹیفکیٹ",
    subtitle="(انکم ٹیکس آرڈیننس 2001 کی دفعہ 149 کے تحت منہا کردہ انکم ٹیکس)",
    # LRI (U+2066) ... PDI (U+2069) isolate each date so RTL layout cannot reorder it.
    tax_year="ٹیکس سال 2026 (\u206601-07-2025\u2069 تا \u206630-06-2026\u2069)",
    employer_ntn="آجر کا این ٹی این", employee_name="ملازم کا نام", cnic="شناختی کارڈ نمبر",
    ntn="این ٹی این", designation="عہدہ", employee_number="ملازم نمبر",
    iban="تنخواہ اکاؤنٹ (IBAN)", month="مہینہ", gross="مجموعی تنخواہ (روپے)",
    tax="منہا شدہ انکم ٹیکس (روپے)", net="خالص ادائیگی (روپے)", total="کل",
    declaration="تصدیق کی جاتی ہے کہ مندرجہ بالا ٹیکس تنخواہ سے منہا کر کے "
    "سرکاری خزانے میں جمع کرایا گیا۔",
    issued_on="تاریخ اجراء", signatory="مجاز دستخط کنندہ، شعبہ مالیات",
    employer_name=data.EMPLOYER_NAME_UR, employee_name_value=data.EMPLOYEE_NAME_UR,
    designation_value=data.EMPLOYEE_DESIGNATION_UR, month_names=data.MONTH_NAMES_UR,
)  # fmt: skip

ROMAN_URDU = CertificateLabels(
    language="ROMAN_UR", direction="ltr",
    title="TANKHWAH AUR TAX KATOTI CERTIFICATE",
    subtitle="(Income Tax Ordinance 2001 ki dafa 149 ke tehat kaata gaya income tax)",
    tax_year="Tax Saal 2026 (01-07-2025 se 30-06-2026)",
    employer_ntn="Aajir ka NTN", employee_name="Mulazim ka naam", cnic="Shanakhti card number",
    ntn="NTN", designation="Ohda", employee_number="Mulazim number",
    iban="Tankhwah account (IBAN)", month="Mahina", gross="Kul tankhwah (Rs.)",
    tax="Kaata gaya income tax (Rs.)", net="Khalis adaigi (Rs.)", total="Kul",
    declaration="Tasdeeq ki jati hai ke upar diya gaya tax tankhwah se kaat kar sarkari "
    "khazane mein jama karaya gaya.",
    issued_on="Jaari karne ki tareekh", signatory="Majaz dastakhat kunanda, Shoba-e-Maliyat",
    employer_name=data.EMPLOYER_NAME.upper(), employee_name_value=data.EMPLOYEE_NAME,
    designation_value=data.EMPLOYEE_DESIGNATION, month_names=data.MONTH_NAMES_ROMAN_UR,
)  # fmt: skip

_STYLE = """
* { box-sizing: border-box; }
body { margin: 0; background: #fff; color: #111;
  font-family: 'Noto Nastaliq Urdu', 'Segoe UI', 'Times New Roman', serif; }
.page { width: 1240px; min-height: 1754px; padding: 90px 100px; }
.head { text-align: center; border-bottom: 3px double #222; padding-bottom: 18px; }
.employer { font-size: 34px; font-weight: 700; letter-spacing: 1px; }
.address { font-size: 19px; margin-top: 6px; }
h1 { font-size: 30px; margin: 34px 0 6px; text-align: center; text-decoration: underline; }
.sub { text-align: center; font-size: 18px; }
.year { text-align: center; font-size: 21px; font-weight: 700; margin: 14px 0 26px; }
table { width: 100%; border-collapse: collapse; font-size: 20px; }
.details td { padding: 7px 4px; }
.details td.k { width: 36%; font-weight: 700; }
.months th, .months td { border: 1px solid #333; padding: 8px 10px; }
.months th { background: #e9e9e9; }
.months td.n { text-align: right; font-variant-numeric: tabular-nums; }
.months tr.total td { font-weight: 700; }
.decl { margin-top: 30px; font-size: 19px; }
.sign { margin-top: 90px; display: flex; justify-content: space-between; font-size: 19px; }
.line { border-top: 1px solid #222; width: 380px; padding-top: 6px; text-align: center; }
.stamp { width: 180px; height: 180px; border: 4px solid #555; border-radius: 50%;
  display: flex; align-items: center; justify-content: center; text-align: center;
  font-size: 15px; transform: rotate(-14deg); color: #444; }
.foot { margin-top: 60px; font-size: 13px; color: #666; text-align: center; }
"""


def _value(field: str, text: str) -> str:
    # <bdi> isolates the value's direction: without it, an NTN like 0912345-7 inside
    # a right-to-left Urdu line is reordered on screen to 7-0912345.
    return f'<bdi data-field="{field}">{escape(text)}</bdi>'


def _details(labels: CertificateLabels) -> str:
    rows = [
        (labels.employee_name, _value("employee_name", labels.employee_name_value)),
        (labels.cnic, _value("employee_cnic", data.EMPLOYEE_CNIC)),
        (labels.ntn, _value("employee_ntn", data.EMPLOYEE_NTN)),
        (labels.designation, _value("designation", labels.designation_value)),
        (labels.employee_number, _value("employee_number", data.EMPLOYEE_NUMBER)),
        (labels.iban, _value("employee_iban", data.EMPLOYEE_IBAN)),
    ]
    body = "".join(f'<tr><td class="k">{escape(k)}</td><td>{v}</td></tr>' for k, v in rows)
    return f'<table class="details">{body}</table>'


def _months(labels: CertificateLabels) -> str:
    head = (
        f"<tr><th>{escape(labels.month)}</th><th>{escape(labels.gross)}</th>"
        f"<th>{escape(labels.tax)}</th><th>{escape(labels.net)}</th></tr>"
    )
    rows = "".join(
        f"<tr><td>{escape(labels.month_names[index])} {month.year}</td>"
        f'<td class="n">{data.format_rupees(month.gross)}</td>'
        f'<td class="n">{data.format_rupees(month.tax)}</td>'
        f'<td class="n">{data.format_rupees(month.net)}</td></tr>'
        for index, month in enumerate(data.SALARY_MONTHS)
    )
    total = (
        f'<tr class="total"><td>{escape(labels.total)}</td>'
        f'<td class="n">{_value("total_gross_salary", data.format_rupees(data.TOTAL_GROSS))}</td>'
        f'<td class="n">{_value("total_tax_deducted", data.format_rupees(data.TOTAL_TAX))}</td>'
        f'<td class="n">{_value("total_net_paid", data.format_rupees(data.TOTAL_NET))}</td></tr>'
    )
    return f'<table class="months">{head}{rows}{total}</table>'


def render_certificate_html(labels: CertificateLabels) -> str:
    """A complete, self-contained HTML page for one language variant."""
    issued = data.ISSUE_DATE.strftime("%d-%m-%Y")
    return (
        f'<!doctype html><html lang="{labels.language.lower()}" dir="{labels.direction}">'
        f"<head><meta charset='utf-8'><style>{_STYLE}</style></head><body><div class='page'>"
        f"<div class='head'><div class='employer'>{_value('employer_name', labels.employer_name)}"
        f"</div><div class='address' dir='ltr'>{escape(data.EMPLOYER_ADDRESS)}</div>"
        f"<div class='address'>{escape(labels.employer_ntn)}: "
        f"{_value('employer_ntn', data.EMPLOYER_NTN)}</div></div>"
        f"<h1>{escape(labels.title)}</h1><div class='sub'>{escape(labels.subtitle)}</div>"
        f"<div class='year'>{_value('tax_year', labels.tax_year)}</div>"
        f"{_details(labels)}<br>{_months(labels)}"
        f"<p class='decl'>{escape(labels.declaration)}</p>"
        f"<div class='sign'><div>{escape(labels.issued_on)}: {_value('issue_date', issued)}</div>"
        f"<div class='stamp' dir='ltr'>ZARNAB TEXTILE<br>FINANCE DEPT.</div>"
        f"<div class='line'>{escape(labels.signatory)}</div></div>"
        "<div class='foot' dir='ltr'>Synthetic test document - FinBot P-26-S-01. Contains no real "
        "person's data.</div></div></body></html>"
    )
