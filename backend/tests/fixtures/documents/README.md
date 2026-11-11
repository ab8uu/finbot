# Document-kind fixtures (FR-DOC-01)

Synthetic withholding tax certificates, invoices and bank statements, rendered as HTML, degraded to look like office scans, and read by the real PaddleOCR engine. Every name and number is invented under the rules in `../demo/README.md`. NTN-shaped numbers start with `0`, and each page carries a "synthetic test document" footer.

Regenerate from `backend/` with `uv run --group fixtures python -m scripts.generate_document_kind_fixtures`. The values printed on every scan are in `truth.json`, and `ocr/` holds what the engine read. Tests run on those OCR files, so they need no models.

| Set | Scans | Fields right | Role |
|---|---|---|---|
| dev (`withholding_certificate_*`, `invoice_*`) | 6, one per kind and language | 93 / 93 | Used while building the extractor |
| held-out 1 (`holdout_*`) | 4: new wordings, "Label: value" layout | 51 / 62 when first scored | Its failures led to two general fixes. It no longer counts as unseen |
| held-out 2 (`holdout2_*`) | 3: new wordings | **50 / 52 (96%)** | Scored once after the fixes and never tuned on |
| statements, dev (`bank_statement_*`) | 4: three languages and a two-page PDF | 216 / 216 | Used to fix the closing balance and Urdu column placement |
| statements, held-out (`holdout_bank_statement_en`) | 1: other column wordings | **54 / 54** | Scored once and never tuned on |

A confirmed statement's rows become a record import (`StatementImportService`), so the mapping step, row validation and reconciliation treat it like a bank's CSV export.

## Known limits

- **Urdu "label: value" on one line** (held-out 1, Urdu certificate): the detector returns the label and value as one line. The Urdu recogniser then drops the Latin letters and digits, so no value is read. Splitting such lines by script inside the OCR engine was tried. It fixed some fields and broke others, including the demo salary certificate, so it was not kept. The fields come up on the review screen as "not found", and the user enters them (UC-05).
- A long company name can be misspelt by the OCR. The user corrects it at review.
- A bare "NTN" label in Urdu was not matched on held-out 2's invoice.
