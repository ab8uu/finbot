"""UC-04 step 6: is this document what the user said it is?

M2 reads salary certificates only. A document counts as one when it calls
itself a certificate (in English, Roman Urdu or Urdu) AND carries at least
two of the gross / tax / net columns of the monthly table. The table alone
would accept a payslip; the word alone would accept any certificate.
"""

from __future__ import annotations

from finbot.domain.enums import DocumentType
from finbot.interfaces.ocr_engine import OcrResult
from finbot.services.document_intelligence.field_extractor import (
    COLUMN_LABELS,
    LABEL_MATCH_THRESHOLD,
)
from finbot.services.document_intelligence.text_matching import best_similarity, fold

CERTIFICATE_WORDS = ("certificate", "سرٹیفکیٹ")
MIN_TABLE_COLUMNS = 2


def classify(ocr: OcrResult) -> DocumentType | None:
    """The document type, or None when it is not one FinBot can read."""
    lines = [line.text for page in ocr.pages for line in page.lines]
    columns: set[str] = set()
    other_lines = []
    for text in lines:
        matched = {
            name
            for name, wordings in COLUMN_LABELS.items()
            if best_similarity(text, wordings) >= LABEL_MATCH_THRESHOLD
        }
        columns |= matched
        if not matched:
            other_lines.append(text)
    named = any(
        best_similarity(word, CERTIFICATE_WORDS) >= LABEL_MATCH_THRESHOLD
        for text in other_lines
        for word in fold(text).split()
    )
    if named and len(columns) >= MIN_TABLE_COLUMNS:
        return DocumentType.SALARY_CERTIFICATE
    return None
