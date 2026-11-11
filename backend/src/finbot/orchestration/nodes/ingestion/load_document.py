"""Node: fetch and decrypt the uploaded file, in memory only."""

from __future__ import annotations

from finbot.domain.models.document import ORIGINAL_PART, part_context, part_ref
from finbot.orchestration.nodes.ingestion.dependencies import (
    DocumentGoneError,
    IngestionDependencies,
)
from finbot.orchestration.state import IngestionState


class LoadDocument:
    """The plaintext file and its data key never leave this worker's memory."""

    def __init__(self, dependencies: IngestionDependencies) -> None:
        """Dependencies are shared by every run."""
        self._deps = dependencies

    async def __call__(self, state: IngestionState) -> IngestionState:
        """Load a document that is still being processed, or fail the run."""
        async with self._deps.unit_of_work() as unit:
            document = await unit.documents.get(state["document_id"])
        if (
            document is None
            or not document.is_processing
            or document.storage_ref is None
            or document.wrapped_data_key is None
        ):
            raise DocumentGoneError(str(state["document_id"]))
        data_key = self._deps.cipher.unwrap(document.wrapped_data_key)
        sealed = await self._deps.blob_store.get(part_ref(document.storage_ref, ORIGINAL_PART))
        file = self._deps.cipher.decrypt(
            data_key, sealed, context=part_context(document.document_id, ORIGINAL_PART)
        )
        return {
            "user_id": document.user_id,
            "tax_year": document.tax_year,
            "document_type": document.document_type,
            "mime_type": document.mime_type,
            "storage_ref": document.storage_ref,
            "file": file,
            "data_key": data_key,
        }
