"""Node: UC-05, mask the recognised text and keep the masked copy (UC-04 step 5).

The masked copy is the only form of the document's text that any later
outbound call may use, so it is stored (encrypted, under the document's own
key). The raw text stays in this run's memory for extraction. The audit
entry records how many spans of each type were masked - never their values.
"""

from __future__ import annotations

import asyncio
from collections import Counter

from finbot.domain.enums import AuditAction, DocumentStatus
from finbot.domain.models.document import MASKED_TEXT_PART, part_context, part_ref
from finbot.orchestration.nodes.ingestion.dependencies import IngestionDependencies
from finbot.orchestration.state import IngestionState


class MaskPii:
    """A masking failure propagates: text is never forwarded unmasked (UC-05 E1.2)."""

    def __init__(self, dependencies: IngestionDependencies) -> None:
        """Dependencies are shared by every run."""
        self._deps = dependencies

    async def __call__(self, state: IngestionState) -> IngestionState:
        """Mask, store the masked copy, and move the document to Masked."""
        masked = await asyncio.to_thread(self._deps.masker.mask, state["ocr"].text)
        sealed = self._deps.cipher.encrypt(
            state["data_key"],
            masked.text.encode(),
            context=part_context(state["document_id"], MASKED_TEXT_PART),
        )
        await self._deps.blob_store.put(part_ref(state["storage_ref"], MASKED_TEXT_PART), sealed)
        counts = Counter(span.pii_type.value for span in masked.spans)
        await self._deps.record_transition(
            state["document_id"],
            DocumentStatus.MASKED,
            AuditAction.DOCUMENT_MASKED,
            masked_spans=sum(counts.values()),
            masked_types=sorted(counts),
        )
        return {}
