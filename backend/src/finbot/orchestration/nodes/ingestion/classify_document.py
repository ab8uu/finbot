from __future__ import annotations

from finbot.domain.enums import DocumentType, RejectionReason
from finbot.orchestration.state import IngestionState
from finbot.services.document_intelligence.document_classifier import is_kind

DETECTION_ORDER = (
    DocumentType.SALARY_CERTIFICATE,
    DocumentType.WITHHOLDING_CERTIFICATE,
    DocumentType.INVOICE,
    DocumentType.BANK_STATEMENT,
)


class ClassifyDocument:
    async def __call__(self, state: IngestionState) -> IngestionState:
        if state.get("detect_type", False):
            for kind in DETECTION_ORDER:
                if is_kind(kind, state["ocr"]):
                    return {"document_type": kind}
            return {"rejection": RejectionReason.UNSUPPORTED_DOCUMENT_TYPE}
        if not is_kind(state["document_type"], state["ocr"]):
            return {"rejection": RejectionReason.UNSUPPORTED_DOCUMENT_TYPE}
        return {}
