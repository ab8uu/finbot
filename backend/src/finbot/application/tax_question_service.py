"""UC-10 steps 1 and 8, A3.8: asking a tax question, and reading answers back.

The question is checked here, at once, then sealed - encrypted under its own
data key - and queued; the worker masks it before anything else reads it
(UC-10 step 2), so the API never stores a question readable. A follow-up
names its conversation and the drafter sees the earlier turns (A3.8). The
owner polls the question until it completes; anyone else's question or
conversation answers exactly like a missing one.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

import structlog

from finbot.domain.enums import AuditAction, JobStatus, JobType, QueryOutcome, RunStatus
from finbot.domain.exceptions import (
    FieldValidationError,
    ServiceUnavailableError,
    TaxQueryNotFoundError,
)
from finbot.domain.models.audit import query_event
from finbot.domain.models.job import Job
from finbot.domain.models.knowledge_base import EvidenceRecord
from finbot.domain.models.tax import Conversation, TaxQuery, checked_question, question_context
from finbot.domain.small_talk import SmallTalk, small_talk, small_talk_language, small_talk_reply
from finbot.domain.tax_year import FIRST_TAX_YEAR, LAST_TAX_YEAR
from finbot.interfaces.clock import IClock
from finbot.interfaces.document_cipher import IDocumentCipher
from finbot.interfaces.job_queue import IJobQueue
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork, UnitOfWorkFactory

# A conversation shows at most this many turns; the drafter uses only the last three.
CONVERSATION_TURNS = 50

_logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class QueryView:
    """A question with the evidence it shows, resolved to citable records, in order."""

    query: TaxQuery
    evidence: tuple[EvidenceRecord, ...]


def checked_tax_year(tax_year: int | None) -> int | None:
    """A tax year the Ordinance has, or none selected."""
    if tax_year is not None and not FIRST_TAX_YEAR <= tax_year <= LAST_TAX_YEAR:
        raise FieldValidationError("tax_year", ["unsupported_tax_year"])
    return tax_year


class TaxQuestionService:
    """Everything is injected; this class reads no configuration."""

    def __init__(
        self,
        *,
        unit_of_work: UnitOfWorkFactory,
        cipher: IDocumentCipher,
        job_queue: IJobQueue,
        clock: IClock,
    ) -> None:
        """Collaborators come from the composition root."""
        self._unit_of_work = unit_of_work
        self._cipher = cipher
        self._job_queue = job_queue
        self._clock = clock

    async def ask(
        self,
        user_id: UUID,
        question: str,
        *,
        tax_year: int | None = None,
        conversation_id: UUID | None = None,
    ) -> TaxQuery:
        """UC-10 step 1: check, seal and queue the question."""
        text = checked_question(question)
        selected = checked_tax_year(tax_year)
        now = self._clock.now()
        query_id = uuid4()
        kind = small_talk(text)
        if kind is not None:
            return await self._answer_small_talk(user_id, text, kind, conversation_id, now)
        key = self._cipher.new_data_key()
        sealed = self._cipher.encrypt(
            key.plaintext, text.encode("utf-8"), context=question_context(query_id)
        )
        async with self._unit_of_work() as unit:
            conversation = await _conversation_for(unit, user_id, conversation_id, now)
            query = TaxQuery(
                query_id=query_id,
                user_id=user_id,
                conversation_id=conversation.conversation_id,
                question_text=None,
                status=RunStatus.QUEUED,
                asked_at=now,
                sealed_question=sealed,
                wrapped_key=key.wrapped,
                tax_year=selected,
            )
            job = Job(uuid4(), JobType.TAX_QUERY, query_id, user_id, JobStatus.QUEUED, now)
            await unit.tax.add_query(query)
            await unit.jobs.add(job)
            await unit.audit.record(
                query_event(
                    AuditAction.TAX_QUESTION_ASKED,
                    now,
                    actor_id=user_id,
                    query_id=query_id,
                    conversation_id=str(query.conversation_id),
                    follow_up=conversation_id is not None,
                    selected_tax_year=selected,
                )
            )
            await unit.commit()
        try:
            await self._job_queue.enqueue_tax_question(job.job_id)
        except ServiceUnavailableError:
            _logger.warning("tax_question_enqueue_deferred", job_id=str(job.job_id))
        return query

    async def _answer_small_talk(
        self,
        user_id: UUID,
        text: str,
        kind: SmallTalk,
        conversation_id: UUID | None,
        now: datetime,
    ) -> TaxQuery:
        """A greeting, thanks or "what can you do?": answered now, with no model or job."""
        language = small_talk_language(text)
        async with self._unit_of_work() as unit:
            conversation = await _conversation_for(unit, user_id, conversation_id, now)
            query = TaxQuery(
                query_id=uuid4(),
                user_id=user_id,
                conversation_id=conversation.conversation_id,
                # A fixed phrase: nothing personal to mask or seal.
                question_text=text,
                status=RunStatus.COMPLETED,
                asked_at=now,
                language=language,
                answer_text=small_talk_reply(kind, language),
                outcome=QueryOutcome.GENERAL_REPLY,
                question_english=text,
                completed_at=now,
            )
            await unit.tax.add_query(query)
            await unit.audit.record(
                query_event(
                    AuditAction.TAX_QUESTION_ASKED,
                    now,
                    actor_id=user_id,
                    query_id=query.query_id,
                    conversation_id=str(query.conversation_id),
                    follow_up=conversation_id is not None,
                    selected_tax_year=None,
                    small_talk=kind.value,
                )
            )
            await unit.commit()
        return query

    async def get(self, user_id: UUID, query_id: UUID) -> QueryView:
        """One question, polled until it completes (UC-10 step 8)."""
        async with self._unit_of_work() as unit:
            query = await unit.tax.get_query(query_id)
            if query is None or query.user_id != user_id:
                raise TaxQueryNotFoundError("no such question for this user")
            return QueryView(query, await _evidence(unit, query.citations))

    async def conversation(self, user_id: UUID, conversation_id: UUID) -> Sequence[QueryView]:
        """A conversation's questions, oldest first (A3.8); none yet in a chat begun otherwise."""
        async with self._unit_of_work() as unit:
            found = await unit.tax.get_conversation(conversation_id)
            if found is None or found.user_id != user_id:
                raise TaxQueryNotFoundError("no such conversation for this user")
            queries = await unit.tax.list_queries(
                user_id, conversation_id=conversation_id, limit=CONVERSATION_TURNS
            )
            return [QueryView(q, await _evidence(unit, q.citations)) for q in reversed(queries)]

    async def recent(self, user_id: UUID) -> Sequence[TaxQuery]:
        """The user's questions, newest first."""
        async with self._unit_of_work() as unit:
            return await unit.tax.list_queries(user_id)


async def _conversation_for(
    unit: IUnitOfWork, user_id: UUID, conversation_id: UUID | None, now: datetime
) -> Conversation:
    """A new conversation, or the user's named one, marked active now."""
    if conversation_id is None:
        conversation = Conversation(uuid4(), user_id, now, now)
        await unit.tax.add_conversation(conversation)
        return conversation
    found = await unit.tax.get_conversation(conversation_id, for_update=True)
    if found is None or found.user_id != user_id:
        raise FieldValidationError("conversation_id", ["unknown_conversation"])
    touched = found.touched(now)
    await unit.tax.save_conversation(touched)
    return touched


async def _evidence(unit: IUnitOfWork, evidence_ids: Sequence[UUID]) -> tuple[EvidenceRecord, ...]:
    """The records in the order given; the knowledge base never deletes one that is cited."""
    if not evidence_ids:
        return ()
    found = {r.evidence_id: r for r in await unit.knowledge_base.get_evidence(evidence_ids)}
    return tuple(found[i] for i in evidence_ids if i in found)
