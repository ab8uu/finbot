"""UC-12 Retrieve FBR Evidence, as the use cases that include it call it.

UC-10 (ask), UC-11 (calculate) and UC-13 (notices) all need the same thing:
the law relevant to a masked question, as in force on the date that matters,
recorded so it can be audited later. This is that one entry point:

1. resolve the effective date by A1.1's four rules;
2. find the active knowledge-base version and check it covers that date -
   if not, decline with the reason (E4.1), and audit the decline;
3. retrieve (steps 2-6, with E2.3 and E3.4 fallbacks);
4. store every returned provision version as evidence and audit the
   retrieval with the date, the rule that chose it, the mode and the ids of
   what was returned (post-condition 3, FR-VER-04).

An empty evidence set is a valid outcome (E1.3): the caller must escalate
on it and never answer. Audit details hold ids, dates and codes only - never
the question, which may hold personal context even after masking.
"""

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
    """No active knowledge-base version covers the effective date (UC-12 E4.1)."""

    def __init__(self, reason: RetrievalDeclineReason, effective_date: EffectiveDate) -> None:
        """Keep the reason code and the date that could not be served."""
        super().__init__(f"{reason.value} on {effective_date.value.isoformat()}")
        self.reason = reason
        self.effective_date = effective_date


@dataclass(frozen=True, slots=True)
class RetrievalRequest:
    """One inclusion of UC-12. ``masked_query`` must already have passed the PII masker."""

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
    """What reasoning cites and verification checks against."""

    retrieval_id: UUID
    knowledge_base: KnowledgeBaseVersion
    effective_date: EffectiveDate
    mode: RetrievalMode
    evidence: tuple[RetrievedEvidence, ...]

    @property
    def must_escalate(self) -> bool:
        """E1.3: nothing relevant was found, so nothing may be answered."""
        return not self.evidence

    @property
    def evidence_ids(self) -> tuple[UUID, ...]:
        """The stored ids of the evidence, in rank order."""
        return tuple(item.evidence_id for item in self.evidence)


class EvidenceRetrieval:
    """Shared by every request; holds no per-request state."""

    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        retriever: EvidenceRetriever,
        clock: IClock,
        *,
        embedding_model: str,
    ) -> None:
        """The database, the retriever, time, and the id of the model embedding questions."""
        self._unit_of_work = unit_of_work
        self._retriever = retriever
        self._clock = clock
        self._embedding_model = embedding_model

    async def retrieve(self, request: RetrievalRequest) -> RetrievalOutcome:
        """Resolve the date, check the knowledge base, retrieve and record."""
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
