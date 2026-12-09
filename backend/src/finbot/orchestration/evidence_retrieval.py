from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from uuid import UUID, uuid4

import structlog

from finbot.domain.enums import (
    AuditAction,
    RetrievalDeclineReason,
    RetrievalMode,
    RetrievalPurpose,
)
from finbot.domain.models.audit import retrieval_event
from finbot.domain.models.knowledge_base import KnowledgeBaseVersion, RetrievedEvidence
from finbot.domain.tax_year import EffectiveDate, pakistan_date, resolve_effective_date
from finbot.interfaces.clock import IClock
from finbot.interfaces.repositories.unit_of_work import UnitOfWorkFactory
from finbot.services.retrieval.retriever import DEFAULT_TOP_K, EvidenceQuery, EvidenceRetriever

_logger = structlog.get_logger(__name__)


class RetrievalDeclinedError(Exception):
    def __init__(self, reason: RetrievalDeclineReason, effective_date: EffectiveDate) -> None:
        super().__init__(f"{reason.value} on {effective_date.value.isoformat()}")
        self.reason = reason
        self.effective_date = effective_date


@dataclass(frozen=True, slots=True)
class RetrievalRequest:
    user_id: UUID
    masked_query: str
    purpose: RetrievalPurpose
    record_date: date | None = None
    selected_tax_year: int | None = None
    document_tax_year: int | None = None
    topics: tuple[str, ...] = ()
    top_k: int = DEFAULT_TOP_K


@dataclass(frozen=True, slots=True)
class RetrievalOutcome:
    retrieval_id: UUID
    knowledge_base: KnowledgeBaseVersion
    effective_date: EffectiveDate
    mode: RetrievalMode
    evidence: tuple[RetrievedEvidence, ...]

    @property
    def must_escalate(self) -> bool:
        return not self.evidence

    @property
    def evidence_ids(self) -> tuple[UUID, ...]:
        return tuple(item.evidence_id for item in self.evidence)


class EvidenceRetrieval:
    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        retriever: EvidenceRetriever,
        clock: IClock,
        *,
        embedding_model: str,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._retriever = retriever
        self._clock = clock
        self._embedding_model = embedding_model

    async def retrieve(self, request: RetrievalRequest) -> RetrievalOutcome:
        now = self._clock.now()
        effective = resolve_effective_date(
            today=pakistan_date(now),
            record_date=request.record_date,
            selected_tax_year=request.selected_tax_year,
            document_tax_year=request.document_tax_year,
        )
        retrieval_id = uuid4()
        async with self._unit_of_work() as unit:
            knowledge_base = await unit.knowledge_base.active_version()
        if knowledge_base is None or not knowledge_base.covers(effective.value):
            reason = (
                RetrievalDeclineReason.NO_ACTIVE_KNOWLEDGE_BASE
                if knowledge_base is None
                else RetrievalDeclineReason.DATE_OUTSIDE_COVERAGE
            )
            await self._record_decline(request, retrieval_id, effective, reason, knowledge_base)
            raise RetrievalDeclinedError(reason, effective)

        found = await self._retriever.retrieve(
            EvidenceQuery(
                masked_query=request.masked_query,
                effective_date=effective.value,
                knowledge_base=knowledge_base.version_id,
                top_k=request.top_k,
                topics=request.topics,
                vectors_comparable=knowledge_base.embedding_model == self._embedding_model,
            )
        )
        async with self._unit_of_work() as unit:
            await unit.knowledge_base.record_evidence([item.as_record() for item in found.evidence])
            await unit.audit.record(
                retrieval_event(
                    AuditAction.EVIDENCE_RETRIEVED,
                    now,
                    actor_id=request.user_id,
                    retrieval_id=retrieval_id,
                    purpose=request.purpose.value,
                    knowledge_base_version=str(knowledge_base.version_id),
                    effective_date=effective.value.isoformat(),
                    effective_date_source=effective.source.value,
                    retrieval_mode=found.mode.value,
                    top_k=request.top_k,
                    evidence_ids=[str(item.evidence_id) for item in found.evidence],
                    provision_versions=[item.provision.version_id for item in found.evidence],
                )
            )
            await unit.commit()
        _logger.info(
            "evidence_retrieved",
            retrieval_id=str(retrieval_id),
            mode=found.mode.value,
            effective_date=effective.value.isoformat(),
            evidence=len(found.evidence),
        )
        return RetrievalOutcome(retrieval_id, knowledge_base, effective, found.mode, found.evidence)

    async def _record_decline(
        self,
        request: RetrievalRequest,
        retrieval_id: UUID,
        effective: EffectiveDate,
        reason: RetrievalDeclineReason,
        knowledge_base: KnowledgeBaseVersion | None,
    ) -> None:
        async with self._unit_of_work() as unit:
            await unit.audit.record(
                retrieval_event(
                    AuditAction.EVIDENCE_RETRIEVAL_DECLINED,
                    self._clock.now(),
                    actor_id=request.user_id,
                    retrieval_id=retrieval_id,
                    purpose=request.purpose.value,
                    reason=reason.value,
                    knowledge_base_version=None
                    if knowledge_base is None
                    else str(knowledge_base.version_id),
                    effective_date=effective.value.isoformat(),
                    effective_date_source=effective.source.value,
                )
            )
            await unit.commit()
        _logger.warning(
            "evidence_retrieval_declined",
            retrieval_id=str(retrieval_id),
            reason=reason.value,
            effective_date=effective.value.isoformat(),
        )
