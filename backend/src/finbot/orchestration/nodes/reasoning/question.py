from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any
from uuid import UUID, uuid4

import structlog

from finbot.domain.enums import (
    AuditAction,
    QueryOutcome,
    RetrievalMode,
    RetrievalPurpose,
    SupportStatus,
)
from finbot.domain.models.audit import query_event
from finbot.domain.models.tax import QueryResult, TaxQuery, VerificationResult, question_context
from finbot.domain.tax_year import tax_year_of
from finbot.interfaces.llm_service import LlmUnavailableError
from finbot.orchestration.evidence_retrieval import RetrievalDeclinedError, RetrievalRequest
from finbot.orchestration.nodes.reasoning.dependencies import (
    ReasoningDependencies,
    SubjectGoneError,
)
from finbot.orchestration.nodes.reasoning.records import (
    CLAIMS_NOT_SUPPORTED,
    NO_RELEVANT_EVIDENCE,
    case_summary,
    cited_evidence_ids,
    verification_notes,
)
from finbot.orchestration.reasoning_state import QuestionState
from finbot.services.reasoning.explanation_drafter import HISTORY_TURNS, Exchange
from finbot.services.reasoning.question_translator import QuestionTranslator
from finbot.services.reasoning.router import route

UNANSWERED_TURN = "(FinBot could not answer this from the law it holds.)"
ANSWERED_OUTCOMES = frozenset(
    {
        QueryOutcome.ANSWERED,
        QueryOutcome.DEGRADED_RETRIEVAL,
        QueryOutcome.EVIDENCE_ONLY,
        QueryOutcome.GENERAL_REPLY,
    }
)

_logger = structlog.get_logger(__name__)


class PrepareQuestion:
    def __init__(self, dependencies: ReasoningDependencies) -> None:
        self._deps = dependencies

    async def __call__(self, state: QuestionState) -> QuestionState:
        query = await self._start(state)
        if not query.is_masked:
            query = await self._mask(query)
        async with self._deps.unit_of_work() as unit:
            earlier = await unit.tax.list_queries(
                query.user_id, conversation_id=query.conversation_id
            )
        turns = [
            Exchange(q.question_text, _turn_text(q))
            for q in reversed(earlier)
            if q.query_id != query.query_id and q.question_text is not None and q.is_finished
        ]
        return {"query": query, "history": tuple(turns[-HISTORY_TURNS:])}

    async def _start(self, state: QuestionState) -> TaxQuery:
        async with self._deps.unit_of_work() as unit:
            query = await unit.tax.get_query(state["query_id"], for_update=True)
            if query is None or query.is_finished:
                raise SubjectGoneError(str(state["query_id"]))
            started = query.started()
            await unit.tax.save_query(started)
            await unit.commit()
        return started

    async def _mask(self, query: TaxQuery) -> TaxQuery:
        if query.sealed_question is None or query.wrapped_key is None:
            raise SubjectGoneError(str(query.query_id))
        cipher = self._deps.cipher
        raw = cipher.decrypt(
            cipher.unwrap(query.wrapped_key),
            query.sealed_question,
            context=question_context(query.query_id),
        ).decode("utf-8")
        masked = await asyncio.to_thread(self._deps.masker.mask, raw)
        del raw
        async with self._deps.unit_of_work() as unit:
            current = await unit.tax.get_query(query.query_id, for_update=True)
            if current is None or current.is_finished:
                raise SubjectGoneError(str(query.query_id))
            done = current.masked(masked.text)
            await unit.tax.save_query(done)
            await unit.commit()
        _logger.info("tax_question_masked", query_id=str(query.query_id), spans=len(masked.spans))
        return done


class RouteQuestion:
    async def __call__(self, state: QuestionState) -> QuestionState:
        query = state["query"]
        return {"route": route(_masked(query), selected_tax_year=query.tax_year)}


class TranslateQuestion:
    def __init__(self, translator: QuestionTranslator) -> None:
        self._translator = translator

    async def __call__(self, state: QuestionState) -> QuestionState:
        masked = _masked(state["query"])
        try:
            english = await self._translator.to_english(masked, state["route"].language)
        except LlmUnavailableError as error:
            _logger.warning("tax_question_translation_unavailable", reason=str(error))
            english = masked
        return {"english": english}


class RetrieveForQuestion:
    def __init__(self, dependencies: ReasoningDependencies) -> None:
        self._deps = dependencies

    async def __call__(self, state: QuestionState) -> QuestionState:
        query, routed = state["query"], state["route"]
        request = RetrievalRequest(
            user_id=query.user_id,
            masked_query=state["english"],
            purpose=RetrievalPurpose.QUESTION,
            selected_tax_year=routed.tax_year,
        )
        try:
            retrieved = await self._deps.retrieval.retrieve(request)
        except RetrievalDeclinedError as declined:
            day = declined.effective_date
            return {
                "result": QueryResult(
                    language=routed.language,
                    outcome=QueryOutcome.OUT_OF_SCOPE,
                    tax_year=tax_year_of(day.value),
                    effective_date=day.value,
                    effective_date_source=day.source,
                    wants_calculation=routed.wants_calculation,
                    question_english=state["english"],
                    escalation_payload=case_summary(
                        declined.reason.value,
                        question=_masked(query),
                        question_english=state["english"],
                        tax_year=tax_year_of(day.value),
                        effective_date=day.value.isoformat(),
                    ),
                )
            }
        if retrieved.must_escalate:
            day = retrieved.effective_date
            general = await self._general_reply(state)
            if general is not None:
                return {
                    "result": QueryResult(
                        language=routed.language,
                        outcome=QueryOutcome.GENERAL_REPLY,
                        tax_year=tax_year_of(day.value),
                        answer_text=general,
                        effective_date=day.value,
                        effective_date_source=day.source,
                        retrieval_mode=retrieved.mode,
                        question_english=state["english"],
                    )
                }
            return {
                "result": QueryResult(
                    language=routed.language,
                    outcome=QueryOutcome.OUT_OF_SCOPE,
                    tax_year=tax_year_of(day.value),
                    effective_date=day.value,
                    effective_date_source=day.source,
                    retrieval_mode=retrieved.mode,
                    wants_calculation=routed.wants_calculation,
                    question_english=state["english"],
                    escalation_payload=case_summary(
                        NO_RELEVANT_EVIDENCE,
                        question=_masked(query),
                        question_english=state["english"],
                        tax_year=tax_year_of(day.value),
                        effective_date=day.value.isoformat(),
                    ),
                )
            }
        return {"retrieval": retrieved}

    async def _general_reply(self, state: QuestionState) -> str | None:
        try:
            return await self._deps.general.reply(
                _masked(state["query"]),
                language=state["route"].language,
                history=state.get("history", ()),
            )
        except LlmUnavailableError as error:
            _logger.warning("tax_question_general_reply_unavailable", reason=str(error))
            return None


class DraftAnswer:
    def __init__(self, dependencies: ReasoningDependencies) -> None:
        self._deps = dependencies

    async def __call__(self, state: QuestionState) -> QuestionState:
        routed, retrieved = state["route"], state["retrieval"]
        day = retrieved.effective_date.value
        try:
            draft = await self._deps.drafter.draft_answer(
                state["english"],
                language=routed.language,
                tax_year=tax_year_of(day),
                effective_date=day,
                evidence=retrieved.evidence,
                history=state.get("history", ()),
            )
        except LlmUnavailableError as error:
            _logger.warning("tax_question_model_unavailable", reason=str(error))
            return {"result": _base(state, QueryOutcome.EVIDENCE_ONLY, retrieved.evidence_ids)}
        return {"draft": draft}


class VerifyAnswer:
    def __init__(self, dependencies: ReasoningDependencies) -> None:
        self._deps = dependencies

    async def __call__(self, state: QuestionState) -> QuestionState:
        retrieved, draft = state["retrieval"], state["draft"]
        degraded = retrieved.mode is not RetrievalMode.FULL
        verdict = await self._deps.verifier.verify(
            draft,
            retrieved.evidence,
            stated_by_user=[_masked(state["query"]), state["english"]],
            degraded=degraded,
            allow_partial=True,
        )
        if verdict.supported:
            outcome = QueryOutcome.DEGRADED_RETRIEVAL if degraded else QueryOutcome.ANSWERED
            result = _base(
                state,
                outcome,
                cited_evidence_ids(retrieved.evidence, verdict.cited_refs),
                answer_text=verdict.partial_answer or draft.answer,
                confidence=verdict.confidence,
                support_status=SupportStatus.SUPPORTED,
            )
        else:
            query, day = state["query"], retrieved.effective_date.value
            result = _base(
                state,
                QueryOutcome.ESCALATED_UNSUPPORTED,
                retrieved.evidence_ids,
                confidence=verdict.confidence,
                support_status=SupportStatus.ESCALATED,
                escalation_payload=case_summary(
                    CLAIMS_NOT_SUPPORTED,
                    evidence=retrieved.evidence,
                    verification=verdict,
                    question=_masked(query),
                    question_english=state["english"],
                    tax_year=tax_year_of(day),
                    effective_date=day.isoformat(),
                ),
            )
        return {"verification": verdict, "result": result}


class RecordAnswer:
    def __init__(self, dependencies: ReasoningDependencies) -> None:
        self._deps = dependencies

    async def __call__(self, state: QuestionState) -> QuestionState:
        result, now = state["result"], self._deps.clock.now()
        verdict, draft = state.get("verification"), state.get("draft")
        async with self._deps.unit_of_work() as unit:
            query = await unit.tax.get_query(state["query_id"], for_update=True)
            if query is None or query.is_finished:
                raise SubjectGoneError(str(state["query_id"]))
            await unit.tax.save_query(query.completed(now, result))
            if verdict is not None and draft is not None:
                await unit.tax.add_verification(
                    VerificationResult(
                        result_id=uuid4(),
                        support_status=verdict.support_status,
                        verification_notes=verification_notes(verdict, model=draft.model),
                        verified_at=now,
                        query_id=query.query_id,
                    )
                )
            retrieved = state.get("retrieval")
            await unit.audit.record(
                query_event(
                    AuditAction.TAX_QUESTION_ANSWERED
                    if result.outcome in ANSWERED_OUTCOMES
                    else AuditAction.TAX_QUESTION_ESCALATED,
                    now,
                    actor_id=query.user_id,
                    query_id=query.query_id,
                    outcome=result.outcome.value,
                    support_status=None
                    if result.support_status is None
                    else result.support_status.value,
                    confidence=None if result.confidence is None else str(result.confidence),
                    language=result.language.value,
                    tax_year=result.tax_year,
                    effective_date=None
                    if result.effective_date is None
                    else result.effective_date.isoformat(),
                    retrieval_id=None if retrieved is None else str(retrieved.retrieval_id),
                    retrieval_mode=None
                    if result.retrieval_mode is None
                    else result.retrieval_mode.value,
                    wants_calculation=result.wants_calculation,
                    failures=[] if verdict is None else list(verdict.failures),
                    citations=[str(c) for c in result.citations],
                )
            )
            await unit.commit()
        _logger.info(
            "tax_question_recorded",
            query_id=str(state["query_id"]),
            outcome=result.outcome.value,
            confidence=result.confidence,
        )
        return {}


def _turn_text(query: TaxQuery) -> str:
    text = query.answer_text or UNANSWERED_TURN
    if query.follow_up_questions:
        text += " FinBot asked: " + " ".join(query.follow_up_questions)
    return text


def _masked(query: TaxQuery) -> str:
    if query.question_text is None:
        raise SubjectGoneError(str(query.query_id))
    return query.question_text


def _base(
    state: QuestionState,
    outcome: QueryOutcome,
    citations: tuple[UUID, ...],
    *,
    answer_text: str | None = None,
    confidence: float | None = None,
    support_status: SupportStatus | None = None,
    escalation_payload: Mapping[str, Any] | None = None,
) -> QueryResult:
    routed, retrieved = state["route"], state["retrieval"]
    draft = state.get("draft")
    day = retrieved.effective_date
    return QueryResult(
        language=routed.language,
        outcome=outcome,
        tax_year=tax_year_of(day.value),
        answer_text=answer_text,
        confidence=confidence,
        support_status=support_status,
        effective_date=day.value,
        effective_date_source=day.source,
        retrieval_mode=retrieved.mode,
        escalation_payload=escalation_payload,
        wants_calculation=routed.wants_calculation,
        question_english=state["english"],
        citations=citations,
        follow_up_questions=() if draft is None else draft.follow_up_questions,
    )
