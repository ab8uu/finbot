"""UC-04 step 6: is this document what the user said it is?

The user chooses the kind when uploading, and the document must confirm it:
it has to call itself one (in English, Roman Urdu or Urdu) AND carry the
labels a document of that kind carries, at least one of them a label the
other kinds lack. The title alone would accept any certificate; the labels
alone would accept a document that merely mentions an NTN.

The salary certificate keeps its own rule: the word, and at least two of the
gross / tax / net columns of its monthly table, which a payslip lacks.
"""

from __future__ import annotations

from finbot.domain.document_kinds import DocumentKind, kind_of
from finbot.domain.enums import DocumentType
from finbot.interfaces.ocr_engine import OcrResult
from finbot.services.document_intelligence.field_extractor import (
    COLUMN_LABELS,
    LABEL_MATCH_THRESHOLD,
    labels_found,
)
from finbot.services.document_intelligence.text_matching import best_similarity, fold

CERTIFICATE_WORDS = ("certificate", "سرٹیفکیٹ")
MIN_TABLE_COLUMNS = 2


def classify(ocr: OcrResult) -> DocumentType | None:
    """Whether the document is a salary certificate (the M2 rule), else None."""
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


def is_kind(document_type: DocumentType, ocr: OcrResult) -> bool:
    """Whether the document is of the kind the user chose."""
    if document_type is DocumentType.SALARY_CERTIFICATE:
        return classify(ocr) is DocumentType.SALARY_CERTIFICATE
    return _matches(kind_of(document_type), ocr)


def _matches(kind: DocumentKind, ocr: OcrResult) -> bool:
    words = [word for page in ocr.pages for line in page.lines for word in fold(line.text).split()]
    titled = any(best_similarity(word, kind.title_words) >= LABEL_MATCH_THRESHOLD for word in words)
    found = labels_found(ocr, kind.labels)
    signed = not kind.signature_labels or bool(found & set(kind.signature_labels))
    return titled and signed and len(found) >= kind.min_labels_found
