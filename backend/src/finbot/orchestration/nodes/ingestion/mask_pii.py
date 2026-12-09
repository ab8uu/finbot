from __future__ import annotations

import asyncio
from collections import Counter

from finbot.domain.enums import AuditAction, DocumentStatus
from finbot.domain.models.document import MASKED_TEXT_PART, part_context, part_ref
from finbot.orchestration.nodes.ingestion.dependencies import IngestionDependencies
from finbot.orchestration.state import IngestionState


class MaskPii:
    def __init__(self, dependencies: IngestionDependencies) -> None:
        self._deps = dependencies

    async def __call__(self, state: IngestionState) -> IngestionState:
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
