from __future__ import annotations

from finbot.domain.enums import RejectionReason
from finbot.orchestration.state import IngestionState
from finbot.services.document_intelligence.document_classifier import is_kind


class ClassifyDocument:
    async def __call__(self, state: IngestionState) -> IngestionState:
        if not is_kind(state["document_type"], state["ocr"]):
            return {"rejection": RejectionReason.UNSUPPORTED_DOCUMENT_TYPE}
        return {}
