"""Node: UC-04 step 6, confirm the document is the type the user selected."""

from __future__ import annotations

from finbot.domain.enums import DocumentType, RejectionReason
from finbot.orchestration.state import IngestionState
from finbot.services.document_intelligence.document_classifier import classify


class ClassifyDocument:
    """A document of another (or no recognisable) type is refused."""

    def __init__(self, expected: DocumentType = DocumentType.SALARY_CERTIFICATE) -> None:
        """M2 accepts salary certificates only."""
        self._expected = expected

    async def __call__(self, state: IngestionState) -> IngestionState:
        """Nothing when the type matches, otherwise the rejection reason."""
        if classify(state["ocr"]) is not self._expected:
            return {"rejection": RejectionReason.UNSUPPORTED_DOCUMENT_TYPE}
        return {}
