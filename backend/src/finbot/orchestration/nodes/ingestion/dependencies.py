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

_PIPELINE_ORDER = (DocumentStatus.UPLOADED, DocumentStatus.MASKED, DocumentStatus.EXTRACTING)


class DocumentGoneError(Exception): ...


@dataclass(frozen=True, slots=True)
class IngestionDependencies:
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
