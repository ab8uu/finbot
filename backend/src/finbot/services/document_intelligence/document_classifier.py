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
    if document_type is DocumentType.SALARY_CERTIFICATE:
        return classify(ocr) is DocumentType.SALARY_CERTIFICATE
    return _matches(kind_of(document_type), ocr)


def _matches(kind: DocumentKind, ocr: OcrResult) -> bool:
    words = [word for page in ocr.pages for line in page.lines for word in fold(line.text).split()]
    titled = any(best_similarity(word, kind.title_words) >= LABEL_MATCH_THRESHOLD for word in words)
    found = labels_found(ocr, kind.labels)
    signed = not kind.signature_labels or bool(found & set(kind.signature_labels))
    return titled and signed and len(found) >= kind.min_labels_found
