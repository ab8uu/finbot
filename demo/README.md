# FinBot demo files

Files to attach in the chat (+ button) during a demo. Every person, company and
number in them is invented; each page says "Synthetic test document".
Regenerate with `uv run --group fixtures python -m scripts.generate_demo_pack`
from `backend/`.

The person in every file is **Areeb Nawaz Khokhar**, a Senior Quality Analyst at
Zarnab Textile Mills, tax year **2026** (July 2025 to June 2026): salary
Rs 300,000 a month (Rs 3,600,000 a year), tax Rs 38,834 a month (Rs 466,000 a
year), net pay Rs 261,166 a month.

| File | Pick in the + menu | What it shows |
|---|---|---|
| `1_salary_certificate_english.pdf` | Salary certificate | Reading a scanned PDF. ID numbers are masked first. The "total tax deducted" is smudged on purpose, so FinBot asks you to confirm it ("Review the values"). |
| `2_salary_certificate_urdu.png` | Salary certificate | The same certificate in Urdu (right to left). |
| `3_salary_certificate_roman_urdu.jpg` | Salary certificate | The same certificate in Roman Urdu, as a phone photo. |
| `4_bank_statement_with_problems.csv` | Bank records | Reconciliation that finds problems: November 2025 salary never credited, March 2026 credited Rs 10,000 short, January 2026 credited twice. The bank writes "ZARNAB TEXTILE MILLS PVT LTD" and still matches. |
| `5_bank_statement_all_matching.xlsx` | Bank records | The same twelve months with every salary credited correctly: reconciliation finds nothing wrong. |
| `6_dividend_withholding_certificate.pdf` | Withholding certificate | Dividend of Rs 120,000, Rs 18,000 deducted under section 150. |
| `7_supplier_invoice.pdf` | Invoice | A sales tax invoice: three items, subtotal Rs 234,000, 18% sales tax Rs 42,120, total Rs 276,120. |

## Suggested demo flow

1. Attach **1** and type *"Is the tax deducted on this certificate right for my salary?"*, then Send.
   Open "Review the values" and confirm the smudged total (Rs 466,000).
2. Attach **4**, switch the mode to **Reconcile**, Send: three problems are found.
3. New chat: attach **1** and **5**, Reconcile: everything matches.
4. Attach **6** and ask *"How is tax on dividends charged?"* (section 150).
5. Attach **2** or **3** and ask in Urdu or Roman Urdu:
   *"Meri salary par kitna tax banta hai?"*
6. Calculate mode, year 2026, *"Rs 300,000 a month"*: Rs 466,000 for the year,
   the same as the certificate. Year 2027 gives Rs 416,000 (the slabs changed).
7. Open a card's "…" menu: **Remove from chat**, **Delete permanently…**.
