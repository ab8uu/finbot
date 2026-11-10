"""Node: UC-04 step 6, confirm the document is the kind the user selected."""

from __future__ import annotations

from finbot.domain.enums import RejectionReason
from finbot.orchestration.state import IngestionState
from finbot.services.document_intelligence.document_classifier import is_kind


class ClassifyDocument:
    """A document of another (or no recognisable) kind is refused."""

    async def __call__(self, state: IngestionState) -> IngestionState:
        """Nothing when the kind matches, otherwise the rejection reason."""
        if not is_kind(state["document_type"], state["ocr"]):
            return {"rejection": RejectionReason.UNSUPPORTED_DOCUMENT_TYPE}
        return {}
