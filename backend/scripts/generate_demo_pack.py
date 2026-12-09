"""Build the demo pack: files a presenter attaches in the chat (demo/ at the repo root).

Usage (from backend/):  uv run --group fixtures python -m scripts.generate_demo_pack

Copies the tested demo fixtures (the salary certificate in three languages and
the bank statement with planted problems) and renders three more: a dividend
withholding certificate, a supplier invoice, and a bank statement in which
every salary matches. Everything is synthetic (SRS 3.3): the people, firms and
numbers are invented, and identifiers start with 0, which no province uses.
"""

from __future__ import annotations

import asyncio
import io
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font
from PIL import Image
from playwright.async_api import async_playwright

from scripts import demo_fixture_data as data
from scripts.certificate_template import ENGLISH, ROMAN_URDU, render_certificate_html

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "backend" / "tests" / "fixtures" / "demo"
OUT = ROOT / "demo"
CLEAN = OUT / "clean"
WIDTH, HEIGHT, DPI = 1240, 1754, 150
NET_SALARY = 261_166

STYLE = """
<style>
 body { font-family: Arial, Helvetica, sans-serif; margin: 70px 80px; color: #111; }
 h1 { font-size: 26px; text-align: center; margin: 0 0 4px; }
 h2 { font-size: 22px; text-align: center; margin: 26px 0 20px; letter-spacing: 1px; }
 .sub { text-align: center; font-size: 15px; color: #333; }
 table { width: 100%; border-collapse: collapse; font-size: 17px; margin-top: 10px; }
 td, th { border: 1px solid #555; padding: 9px 12px; text-align: left; }
 th { background: #eee; }
 td.n, th.n { text-align: right; }
 .foot { position: absolute; bottom: 50px; left: 80px; right: 80px; font-size: 12px;
         color: #666; text-align: center; border-top: 1px solid #aaa; padding-top: 8px; }
 .sign { margin-top: 70px; font-size: 16px; }
</style>
"""
FOOTER = '<div class="foot">Synthetic test document for the FinBot demo. Not a real record.</div>'


def withholding_html() -> str:
    """A dividend withholding certificate (section 150)."""
    rows = [
        ("Name of withholding agent", "Indus Valley Cement Limited"),
        ("Withholding agent NTN", "0845521-3"),
        ("Name of taxpayer", data.EMPLOYEE_NAME),
        ("CNIC", data.EMPLOYEE_CNIC),
        ("Taxpayer NTN", data.EMPLOYEE_NTN),
        ("Tax year", "2026"),
        ("Deducted under section", "150"),
        ("Nature of payment", "Dividend (final interim dividend)"),
        ("Date of payment", "15/04/2026"),
        ("Gross amount paid", "Rs. 120,000"),
        ("Tax deducted", "Rs. 18,000"),
        ("Date of issue", "20/04/2026"),
    ]
    body = "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in rows)
    return f"""<html><head>{STYLE}</head><body>
<h1>INDUS VALLEY CEMENT LIMITED</h1>
<p class="sub">Share Registrar Office, 21-C Main Boulevard, Lahore</p>
<h2>CERTIFICATE OF WITHHOLDING TAX DEDUCTION</h2>
<table>{body}</table>
<p class="sign">Authorised signatory: ______________________<br>Company Secretary</p>
{FOOTER}</body></html>"""


def invoice_html() -> str:
    """A supplier's sales tax invoice with three items."""
    items = [
        ("Laptop, 14-inch business model", 1, 185_000),
        ("Wireless mouse", 2, 3_500),
        ("Office chair, ergonomic", 1, 42_000),
    ]
    subtotal = sum(q * p for _, q, p in items)
    tax = subtotal * 18 // 100
    lines = "".join(
        f"<tr><td>{d}</td><td class='n'>{q}</td>"
        f"<td class='n'>{p:,}</td><td class='n'>{q * p:,}</td></tr>"
        for d, q, p in items
    )
    return f"""<html><head>{STYLE}</head><body>
<h1>MEHRAN COMPUTERS &amp; FURNITURE</h1>
<p class="sub">Shop 7, Hafeez Centre, Gulberg III, Lahore</p>
<h2>SALES TAX INVOICE</h2>
<table>
<tr><th>Invoice No</th><td>MCF-2026-0418</td><th>Invoice Date</th><td>18/02/2026</td></tr>
<tr><th>Seller NTN</th><td>0633107-4</td>
<th>STRN</th><td>0300-6331-0745</td></tr>
<tr><th>Buyer</th><td>{data.EMPLOYEE_NAME}</td><th>Buyer NTN</th><td>{data.EMPLOYEE_NTN}</td></tr>
</table>
<table>
<tr><th>Description</th><th class='n'>Qty</th>
<th class='n'>Unit Price</th><th class='n'>Amount</th></tr>
{lines}
<tr><th colspan=3>Subtotal</th><td class='n'>{subtotal:,}</td></tr>
<tr><th colspan=3>Sales Tax (18%)</th><td class='n'>{tax:,}</td></tr>
<tr><th colspan=3>Total Amount</th><td class='n'><b>{subtotal + tax:,}</b></td></tr>
</table>
{FOOTER}</body></html>"""


def bank_statement_html() -> str:
    """A scanned bank statement: three months of salary credits and bills."""
    rows = []
    balance = 412_350
    opening = balance
    month = date(2026, 4, 1)
    for _ in range(3):
        tag = f"{month:%Y-%m}"
        for day, narration, amount in (
            (5, "ELECTRICITY BILL PAYMENT", -14_500),
            (15, "GROCERY STORE POS", -22_300),
            (28, f"SALARY CREDIT {data.EMPLOYER_NAME_ON_BANK_STATEMENT} {tag}", NET_SALARY),
        ):
            balance += amount
            debit = f"{-amount:,}" if amount < 0 else ""
            credit = f"{amount:,}" if amount > 0 else ""
            rows.append(
                f"<tr><td>{date(month.year, month.month, day):%d/%m/%Y}</td><td>{narration}</td>"
                f"<td class='n'>{debit}</td><td class='n'>{credit}</td>"
                f"<td class='n'>{balance:,}</td></tr>"
            )
        month = date(month.year + month.month // 12, month.month % 12 + 1, 1)
    return f"""<html><head>{STYLE}</head><body>
<h1>Meezan Crescent Bank Limited</h1>
<div class="sub">Gulberg Branch, Lahore</div>
<h2>ACCOUNT STATEMENT</h2>
<table>
<tr><th>Account Title</th><td>{data.EMPLOYEE_NAME}</td></tr>
<tr><th>Account Number</th><td>PK36MCBL0000001123456702</td></tr>
<tr><th>Statement Period</th><td>01/04/2026 to 30/06/2026</td></tr>
<tr><th>Opening Balance</th><td>{opening:,}</td></tr>
<tr><th>Closing Balance</th><td>{balance:,}</td></tr>
</table>
<table>
<tr><th>Date</th><th>Description</th><th class='n'>Debit</th><th class='n'>Credit</th>
<th class='n'>Balance</th></tr>
{"".join(rows)}
</table>
{FOOTER}</body></html>"""


async def render_page(html: str) -> bytes:
    """The page as a PNG, at the size of an A4 scan."""
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        await page.set_content(html, wait_until="load")
        png = await page.screenshot(full_page=False)
        await browser.close()
    return png


async def render_image(html: str, path: Path) -> None:
    """A page saved as a PNG or a phone-camera JPEG, by the file's extension."""
    image = Image.open(io.BytesIO(await render_page(html))).convert("RGB")
    if path.suffix == ".png":
        image.save(path, "PNG")
    else:
        image.save(path, "JPEG", quality=82)


async def render_pdf(html: str, path: Path) -> None:
    """A page image saved as a PDF, the way an office scanner saves one."""
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        page = await browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        await page.set_content(html, wait_until="load")
        png = await page.screenshot(full_page=False)
        await browser.close()
    Image.open(io.BytesIO(png)).convert("RGB").save(path, "PDF", resolution=DPI)


def clean_statement(path: Path) -> None:
    """Twelve months, July 2025 to June 2026, every certified salary credited once."""
    book = Workbook()
    sheet = book.active
    if sheet is None:
        raise RuntimeError("openpyxl made a workbook with no sheet")
    sheet.title = "Statement"
    sheet.append(["Transaction Date", "Narration", "Reference", "Amount (PKR)"])
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    month = date(2025, 7, 1)
    for _ in range(12):
        tag = f"{month:%Y-%m}"
        sheet.append([month + timedelta(days=4), "ELECTRICITY BILL PAYMENT", f"UTL-{tag}", -14_500])
        sheet.append([month + timedelta(days=14), "GROCERY STORE POS", f"POS-{tag}", -22_300])
        sheet.append(
            [
                month + timedelta(days=27),
                f"SALARY CREDIT {data.EMPLOYER_NAME_ON_BANK_STATEMENT} {tag}",
                f"SAL-{tag}",
                NET_SALARY,
            ]
        )
        month = date(month.year + month.month // 12, month.month % 12 + 1, 1)
    for row in sheet.iter_rows(min_row=2):
        row[0].number_format = "DD/MM/YYYY"
        row[3].number_format = "#,##0.00"
    for column, width in zip("ABCD", (16, 58, 14, 16), strict=True):
        sheet.column_dimensions[column].width = width
    book.save(path)


def main() -> None:
    """Write every file into demo/."""
    OUT.mkdir(exist_ok=True)
    for source, name in [
        ("documents/salary_certificate_en.pdf", "1_salary_certificate_english.pdf"),
        ("documents/salary_certificate_ur.png", "2_salary_certificate_urdu.png"),
        ("documents/salary_certificate_roman_ur.jpg", "3_salary_certificate_roman_urdu.jpg"),
        ("transactions/bank_statement_ty2026.csv", "4_bank_statement_with_problems.csv"),
    ]:
        shutil.copyfile(FIXTURES / source, OUT / name)
    clean_statement(OUT / "5_bank_statement_all_matching.xlsx")
    asyncio.run(render_pdf(withholding_html(), OUT / "6_dividend_withholding_certificate.pdf"))
    asyncio.run(render_pdf(invoice_html(), OUT / "7_supplier_invoice.pdf"))
    asyncio.run(render_pdf(bank_statement_html(), OUT / "8_bank_statement_scan.pdf"))
    asyncio.run(render_image(withholding_html(), OUT / "9_dividend_certificate_photo.jpg"))
    asyncio.run(render_image(invoice_html(), OUT / "10_supplier_invoice_image.png"))
    CLEAN.mkdir(exist_ok=True)
    for labels, name in [
        (ENGLISH, "1_salary_certificate_english.pdf"),
        (ROMAN_URDU, "2_salary_certificate_roman_urdu.png"),
    ]:
        html = render_certificate_html(labels)
        render = render_pdf if name.endswith(".pdf") else render_image
        asyncio.run(render(html, CLEAN / name))
    clean_statement(CLEAN / "3_bank_statement_all_matching.xlsx")
    asyncio.run(render_pdf(withholding_html(), CLEAN / "4_dividend_withholding_certificate.pdf"))
    asyncio.run(render_pdf(bank_statement_html(), CLEAN / "5_bank_statement.pdf"))
    sys.stdout.write(f"wrote {OUT}\n")


if __name__ == "__main__":
    main()
