# Demo fixtures

Every file here is **synthetic** (SRS §3.3, NFR-PRI-04). The demo path in brief §1 runs on these files, from the backend tests through the Playwright e2e test, so it is tested on every push.

| Path | What it is | Used by |
|---|---|---|
| `documents/salary_certificate_en.pdf` | Image-only "scanned" PDF, English | UC-04/05/06 (M2), e2e |
| `documents/salary_certificate_ur.png` | Same certificate in Urdu (RTL) | M2 masking and extraction tests |
| `documents/salary_certificate_roman_ur.jpg` | Same certificate in Roman Urdu | M2 masking and extraction tests |
| `transactions/bank_statement_ty2026.csv` | Bank export with planted discrepancies | UC-07/08/09 (M3), e2e |
| `corpus/provisions.json` | Real FBR provisions, cited to the source PDF; word for word the same versions as the knowledge base (`backend/corpus/`), which a test checks | UC-12 (M4), UC-10/11 (M5) |
| `questions.json` | Demo questions in three languages, plus one the system cannot support | UC-10 (M5), e2e |
| `pii_samples.json` | Text holding every identifier type, in three languages | The no-PII-leaves test (M2/M5) |
| `manifest.json` | Ground truth: field values, regions, planted discrepancies, expected tax | All of the above |

## Why no real person can be identified

- CNIC- and NTN-shaped numbers start with `0`. That digit is the province code, and `0` is not assigned to any province.
- The IBAN's check digits are `00`. No valid IBAN can have them; a test checks this with the ISO 13616 checksum.
- Email addresses use the reserved `.test` domain.
- The employer, employee and address are invented. Every page carries a "synthetic test document" footer.

## Planted findings (bank statement vs certificate)

| Month | Class | What happens |
|---|---|---|
| 2025-11 | MISSING | Salary is certified but never credited |
| 2026-03 | INCONSISTENT_AMOUNT | Rs. 10,000 less is credited than the certified net |
| 2026-01 | DUPLICATE | The same credit and reference appear twice |
| all | name variation | `ZARNAB TEXTILE MILLS PVT LTD` vs `Zarnab Textile Mills (Private) Limited`. These records must still **match**, through fuzzy matching. |

The certificate's **total tax deducted** is smudged on purpose. It is the low-confidence field the demo user corrects (UC-06).

## Tax corpus

The text comes from the FBR consolidated Income Tax Ordinance, 2001 (versions dated 31.07.2025 and 30.06.2026; links are in `provisions.json`). Only PDF-extraction artifacts and editorial footnote markers were removed.

Both official versions confirm that the salaried-individual table changed between TY2026 (Finance Act 2025) and TY2027 (Finance Act 2026) for income above Rs. 2,200,000. The demo salary of Rs. 3,600,000 therefore produces Rs. 466,000 under the TY2026 table and Rs. 416,000 under the TY2027 table. The working is in `manifest.json` → `calculation.expected` and serves as the M5 test oracle.

## Regenerating

```bash
cd backend
uv sync --group fixtures && uv run playwright install chromium
uv run --group fixtures python -m scripts.generate_demo_fixtures
```

The output is byte-identical across runs (seed `20261012`). The Urdu variant renders in the system's Arabic-script font (Segoe UI on Windows); Nastaliq is used if `Noto Nastaliq Urdu` is installed.
