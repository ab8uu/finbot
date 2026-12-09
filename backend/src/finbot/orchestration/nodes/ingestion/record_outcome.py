from __future__ import annotations

from dataclasses import replace

from finbot.domain.enums import AuditAction, DocumentStatus
from finbot.domain.models.audit import document_event
from finbot.orchestration.nodes.ingestion.dependencies import (
    DocumentGoneError,
    IngestionDependencies,
)
from finbot.orchestration.state import IngestionState

_OUTCOME_ACTIONS = {
    DocumentStatus.EXTRACTED: AuditAction.DOCUMENT_EXTRACTED,
    DocumentStatus.NEEDS_REVIEW: AuditAction.DOCUMENT_NEEDS_REVIEW,
}


class RecordOutcome:
    def __init__(self, dependencies: IngestionDependencies, status: DocumentStatus) -> None:
        self._deps = dependencies
        self._status = status

    async def __call__(self, state: IngestionState) -> IngestionState:
        fields = state["fields"]
        threshold = self._deps.confidence_threshold
        now = self._deps.clock.now()
        async with self._deps.unit_of_work() as unit:
            document = await unit.documents.get(state["document_id"], for_update=True)
            if document is None:
                raise DocumentGoneError(str(state["document_id"]))
            document = replace(document, document_type=state["document_type"], detect_type=False)
            finished = document.scored(
                min((field.confidence for field in fields), default=0.0), len(state["pages"])
            ).moved_to(self._status)
            await unit.documents.replace_fields(document.document_id, fields)
            await unit.documents.save(finished)
            await unit.audit.record(
                document_event(
                    _OUTCOME_ACTIONS[self._status],
                    now,
                    actor_id=document.user_id,
                    document_id=document.document_id,
                    fields=len(fields),
                    flagged_fields=sum(field.is_flagged(threshold) for field in fields),
                )
            )
            await unit.commit()
        return {"outcome": self._status}


class RejectDocument:
    def __init__(self, dependencies: IngestionDependencies) -> None:
        self._deps = dependencies

    async def __call__(self, state: IngestionState) -> IngestionState:
        reason = state["rejection"]
        now = self._deps.clock.now()
        async with self._deps.unit_of_work() as unit:
            document = await unit.documents.get(state["document_id"], for_update=True)
            if document is None:
                raise DocumentGoneError(str(state["document_id"]))
            await unit.documents.save(document.rejected(reason))
            await unit.audit.record(
                document_event(
                    AuditAction.DOCUMENT_REJECTED,
                    now,
                    actor_id=document.user_id,
                    document_id=document.document_id,
                    reason=reason.value,
                )
            )
            await unit.commit()
        return {"outcome": DocumentStatus.REJECTED}
