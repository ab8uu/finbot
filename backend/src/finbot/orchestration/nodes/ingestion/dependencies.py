"""What the ingestion nodes need, injected once by the composition root."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from finbot.domain.enums import AuditAction, DocumentStatus
from finbot.domain.models.audit import AuditDetailValue, document_event
from finbot.domain.models.document import FinancialDocument
from finbot.interfaces.blob_store import IBlobStore
from finbot.interfaces.clock import IClock
from finbot.interfaces.document_cipher import IDocumentCipher
from finbot.interfaces.ocr_engine import IOcrEngine
from finbot.interfaces.pii_masker import IPiiMasker
from finbot.interfaces.repositories.unit_of_work import UnitOfWorkFactory
from finbot.services.document_intelligence.field_protection import FieldProtector

# The pipeline's own states in order. A re-run after a worker crash resumes a
# document already part-way along, so moving to a stage it has passed is skipped.
_PIPELINE_ORDER = (DocumentStatus.UPLOADED, DocumentStatus.MASKED, DocumentStatus.EXTRACTING)


class DocumentGoneError(Exception):
    """The document was discarded or deleted while it was being processed."""


@dataclass(frozen=True, slots=True)
class IngestionDependencies:
    """Stores, models and policy for one worker process."""

    unit_of_work: UnitOfWorkFactory
    blob_store: IBlobStore
    cipher: IDocumentCipher
    ocr_engine: IOcrEngine
    masker: IPiiMasker
    field_protector: FieldProtector
    clock: IClock
    confidence_threshold: float

    async def record_transition(
        self,
        document_id: UUID,
        status: DocumentStatus,
        action: AuditAction,
        **details: AuditDetailValue,
    ) -> FinancialDocument:
        """Move the document to ``status`` and audit it, in one committed transaction.

        Committing each step lets the owner's status poll show real progress,
        and a document discarded mid-run refuses the move (Figure 4.20).
        """
        now = self._now()
        async with self.unit_of_work() as unit:
            document = await unit.documents.get(document_id, for_update=True)
            if document is None:
                raise DocumentGoneError(str(document_id))
            if _already_past(document.status, status):
                return document
            moved = document.moved_to(status)
            await unit.documents.save(moved)
            await unit.audit.record(
                document_event(
                    action, now, actor_id=moved.user_id, document_id=document_id, **details
                )
            )
            await unit.commit()
            return moved

    def _now(self) -> datetime:
        return self.clock.now()


def _already_past(current: DocumentStatus, target: DocumentStatus) -> bool:
    return (
        current in _PIPELINE_ORDER
        and target in _PIPELINE_ORDER
        and _PIPELINE_ORDER.index(current) >= _PIPELINE_ORDER.index(target)
    )
