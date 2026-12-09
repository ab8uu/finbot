# FinBot demo files and questions

Files to attach in the chat (+ button) during a demo. Every person, company and
number in them is invented; each page says "Synthetic test document".
Regenerate with `uv run --group fixtures python -m scripts.generate_demo_pack`
from `backend/`.

The person in every file is **Areeb Nawaz Khokhar**, a Senior Quality Analyst at
Zarnab Textile Mills, tax year **2026** (July 2025 to June 2026): salary
Rs 300,000 a month (Rs 3,600,000 a year), tax Rs 38,834 a month (Rs 466,000 a
year), net pay Rs 261,166 a month.

**Important:** there is no tax-year picker any more. FinBot reads the year from
your message, and a chat remembers it. The files are for **2026**, so say
"2026" or "2025-26" in the first message of each demo chat. Without a year,
FinBot uses the year in force today (2027).

## The files: every kind FinBot can read

| File | Kind | Format | What it shows |
|---|---|---|---|
| `1_salary_certificate_english.pdf` | Salary certificate | Scanned PDF | ID numbers masked first. The "total tax deducted" is smudged on purpose, so FinBot asks you to confirm it (Rs 466,000). |
| `2_salary_certificate_urdu.png` | Salary certificate | PNG image | The same certificate in Urdu (right to left). |
| `3_salary_certificate_roman_urdu.jpg` | Salary certificate | JPEG phone photo | The same certificate in Roman Urdu. |
| `4_bank_statement_with_problems.csv` | Bank records | CSV | Reconciliation finds 3 problems: November 2025 salary missing, March 2026 Rs 10,000 short, January 2026 credited twice. |
| `5_bank_statement_all_matching.xlsx` | Bank records | Excel | The same 12 months, all correct: reconciliation finds nothing wrong. |
| `6_dividend_withholding_certificate.pdf` | Withholding certificate | Scanned PDF | Dividend Rs 120,000, Rs 18,000 tax deducted (section 150). |
| `7_supplier_invoice.pdf` | Invoice | Scanned PDF | 3 items, subtotal Rs 234,000, 18% sales tax Rs 42,120, total Rs 276,120. |
| `8_bank_statement_scan.pdf` | Bank statement | Scanned PDF | April to June 2026 as a paper statement: salary Rs 261,166 credited each month. |
| `9_dividend_certificate_photo.jpg` | Withholding certificate | JPEG photo | File 6 as a phone photo. |
| `10_supplier_invoice_image.png` | Invoice | PNG image | File 7 as an image. |

## Clean versions: `demo/clean/`

The same documents without the smudge, blur and tilt, for a demo that should
simply work. Each one was read by FinBot's own OCR and extraction and every
value came out confident and valid, so the card shows **Confirmed** with nothing
to review.

| File | Kind |
|---|---|
| `1_salary_certificate_english.pdf` | Salary certificate (49 values) |
| `2_salary_certificate_roman_urdu.png` | Salary certificate, Roman Urdu (49 values) |
| `3_bank_statement_all_matching.xlsx` | Bank records: reconciliation finds nothing wrong |
| `4_dividend_withholding_certificate.pdf` | Withholding certificate (12 values) |
| `5_bank_statement.pdf` | Bank statement (42 values) |

There is no clean Urdu certificate or invoice: even a perfect Urdu page has a
few values the OCR reads unsurely, and the invoice reader does not pick up the
subtotal, so both always ask you to check a value.

## Questions without a document

Each idea is given in English, Roman Urdu and Urdu. Any of the three works.

**Greetings (instant, free)**
- Hello / Assalam o Alaikum / السلام علیکم
- What can you do? / Aap kya kar sakte hain? / آپ کیا کر سکتے ہیں؟

**Tax on salary**
- Who cuts tax from my salary, and when?
- Meri salary se tax kaun kaat'ta hai aur kab?
- میری تنخواہ سے ٹیکس کون کاٹتا ہے اور کب؟

**Tax rates (slabs)**
- What are the income tax rates for salaried people in tax year 2026?
- Tax year 2026 mein salary walon ke liye tax ke rates kya hain?
- ٹیکس سال 2026 میں تنخواہ داروں کے لیے ٹیکس کی شرح کیا ہے؟

**Calculations (FinBot works out the figure)**
- Calculate tax on a salary of 36 lakh for 2026 (Rs 466,000)
- 3 lakh mahana salary pe 2026 ka tax calculate karo (Rs 466,000)
- 3600000 تنخواہ پر 2026 کا ٹیکس calculate کریں (Rs 466,000; write the amount in digits)
- Calculate tax on 36 lakh salary for 2027 (Rs 416,000: the slabs changed)

**Surcharge on high salaries**
- Is there a surcharge on a salary above 1 crore in tax year 2027?
- Kya 2027 mein 1 crore se zyada salary par surcharge lagta hai?
- کیا 2027 میں ایک کروڑ سے زیادہ تنخواہ پر سرچارج لگتا ہے؟

**Tax year and filing**
- What is a tax year in Pakistan?
- Pakistan mein tax year kab se kab tak hota hai?
- پاکستان میں ٹیکس سال کب سے کب تک ہوتا ہے؟
- Do I have to file an income tax return if my employer already cuts tax?
- Agar employer tax kaat leta hai to kya mujhe return file karni hogi?
- اگر آجر ٹیکس کاٹ لیتا ہے تو کیا مجھے ریٹرن جمع کرانی ہوگی؟

**Perks, donations and pension**
- Is the car my company gives me counted as part of my salary for tax?
- Company ki di hui gaari kya meri salary mein shumar hoti hai?
- Can I get a tax benefit for donating to a charity?
- Kya charity ko donation dene se tax mein chhoot milti hai?
- خیرات میں عطیہ دینے سے کیا ٹیکس میں چھوٹ ملتی ہے؟
- Does putting money in an approved pension fund reduce my tax?

**Dividends and prizes**
- How is tax charged on dividends?
- Dividend par tax kaise lagta hai?
- ڈیویڈنڈ پر ٹیکس کیسے لگتا ہے؟
- I won a prize bond. Is tax cut on the prize?
- Prize bond ke inaam par kitna tax katta hai?

**Tax already paid**
- Can I get credit for tax my employer already deducted?
- Jo tax pehle kat chuka hai kya uska credit milta hai?
- جو ٹیکس پہلے کٹ چکا ہے کیا اس کا کریڈٹ ملتا ہے؟

**Out of scope (FinBot politely says it only covers income tax)**
- What is the sales tax on a new car? (sales tax, not income tax)
- What customs duty do I pay on a laptop from Dubai?

## Questions with a document

Attach the file with the + button, type the message, then Send.

| Attach | English | Roman Urdu | Urdu |
|---|---|---|---|
| 1 (English salary certificate) | Is the tax deducted on this certificate right for my salary in 2025-26? | Kya is certificate par 2025-26 ka kata hua tax meri salary ke hisaab se theek hai? | کیا اس سرٹیفکیٹ پر 2025-26 کا کٹا ہوا ٹیکس میری تنخواہ کے حساب سے ٹھیک ہے؟ |
| 2 (Urdu certificate) | Explain this certificate for tax year 2026 | Is certificate ko 2026 ke liye samjhao | ٹیکس سال 2026 کے لیے یہ سرٹیفکیٹ سمجھائیں |
| 3 (Roman Urdu photo) | What does this certificate say about my 2026 tax? | Is certificate ke mutabiq 2026 mein mera kitna tax kata? | اس سرٹیفکیٹ کے مطابق 2026 میں میرا کتنا ٹیکس کٹا؟ |
| 4 (bank CSV, after 1) | Compare my salary certificate with my bank statement for 2025-26 | 2025-26 ke liye mera salary certificate aur bank statement compare karo | 2025-26 کے لیے میرا سیلری سرٹیفکیٹ اور بینک اسٹیٹمنٹ compare کریں |
| 5 (bank Excel, after 1) | Reconcile my 2026 records | 2026 ke records reconcile karo | 2026 کے ریکارڈ reconcile کریں |
| 6 or 9 (dividend) | How is tax on this dividend charged in 2026? | Is dividend par 2026 mein tax kaise laga? | اس ڈیویڈنڈ پر 2026 میں ٹیکس کیسے لگا؟ |
| 7 or 10 (invoice) | Read this invoice for 2026 and tell me the totals | 2026 ki is invoice ka total batao | 2026 کی اس انوائس کا ٹوٹل بتائیں |
| 8 (bank statement scan) | Read my bank statement for 2026 | Mera 2026 ka bank statement parho | میرا 2026 کا بینک اسٹیٹمنٹ پڑھیں |

You can also attach a file and send it with no message: FinBot reads it and
shows what it found.

## Suggested 10-minute demo

1. Type **Hello**: instant reply, no credits used.
2. New chat: attach **1** and ask *"Is the tax deducted on this certificate right
   for my salary in 2025-26?"* Open "Review the values" and confirm Rs 466,000.
3. In the same chat, attach **4** and type *"Compare my salary certificate with my
   bank statement"*: 3 problems found.
4. New chat: *"Calculate tax on a salary of 36 lakh for 2026"*, then
   *"Calculate tax on 36 lakh salary for 2027"*: Rs 466,000, then Rs 416,000.
5. Ask in Roman Urdu: *"Meri salary se tax kaun kaat'ta hai aur kab?"*
6. Ask in Urdu: *"ڈیویڈنڈ پر ٹیکس کیسے لگتا ہے؟"*
7. Open a card's "…" menu: **Remove from chat**, **Delete permanently…**.

A full demo like this costs about $0.50 of credit.
