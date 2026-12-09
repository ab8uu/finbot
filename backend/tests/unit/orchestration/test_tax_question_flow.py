"""UC-10 end to end in the worker: every outcome a question can have, and what is stored."""

from __future__ import annotations

import json
from datetime import date

import pytest

from finbot.domain.enums import (
    AuditAction,
    EffectiveDateSource,
    JobStatus,
    QueryLanguage,
    QueryOutcome,
    RetrievalMode,
    RunStatus,
    SupportStatus,
)
from finbot.domain.models.user import User
from finbot.orchestration.job_records import RunOutcome
from finbot.orchestration.nodes.reasoning.question import UNANSWERED_TURN
from finbot.orchestration.reasoning_runner import MASKING_FAILED
from tests.fakes.harness import Harness, build_harness
from tests.fakes.ingestion import PatternMasker
from tests.fakes.llm import answers_reply, draft_reply, verdicts_reply
from tests.fakes.reasoning import ReasoningHarness
from tests.unit.services.retrieval.knowledge_base import Stores, loaded_stores

S12 = "ITO2001-S12-SALARY"
S149 = "ITO2001-S149-1-SALARY-WITHHOLDING"
WHO = "Who deducts the tax on my salary?"
WEIGHTS = {S149: 0.6, "salary_withholding": 0.5, S12: 0.52, "salary_income": 0.4}
ANSWER = "Your employer deducts it when paying your salary."
CLAIM = (
    "Every person responsible for paying salary deducts tax at the time of payment.",
    ["E1"],
    "Who must deduct tax from salary, and when?",
)


@pytest.fixture
async def stores() -> Stores:
    return await loaded_stores()


@pytest.fixture
def harness() -> Harness:
    return build_harness()


@pytest.fixture
async def user(harness: Harness) -> User:
    return await harness.register_verified()


def _supported(m5: ReasoningHarness) -> None:
    m5.llm.queue("answer", draft_reply(ANSWER, CLAIM))
    m5.llm.queue("answers", answers_reply("The person paying the salary, at payment."))
    m5.llm.queue("verdicts", verdicts_reply(True))


def _retrieved(harness: Harness) -> list[str]:
    """The provision versions the last retrieval returned, in rank order."""
    entry = next(
        e for e in reversed(harness.store.state.audit) if e.action is AuditAction.EVIDENCE_RETRIEVED
    )
    versions = entry.details["provision_versions"]
    assert isinstance(versions, list)
    return versions


def _actions(harness: Harness) -> list[AuditAction]:
    return [entry.action for entry in harness.store.state.audit]


async def test_a_verified_answer_is_stored_with_its_citations_date_and_verdict(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    stores.ask(WHO, WEIGHTS)
    _supported(m5)

    query = await m5.ask(user, WHO, tax_year=2026)

    assert (query.status, query.outcome, query.support_status) == (
        RunStatus.COMPLETED,
        QueryOutcome.ANSWERED,
        SupportStatus.SUPPORTED,
    )
    assert (query.answer_text, query.confidence, query.language) == (
        ANSWER,
        1.0,
        QueryLanguage.EN,
    )
    assert (query.effective_date, query.effective_date_source, query.retrieval_mode) == (
        date(2026, 6, 30),
        EffectiveDateSource.SELECTED_TAX_YEAR,
        RetrievalMode.FULL,
    )
    assert S149 in _retrieved(harness)
    assert m5.evidence_versions(query.citations) == _retrieved(harness)[:1]
    (verdict,) = harness.store.state.tax.verifications
    assert (verdict.query_id, verdict.support_status) == (query.query_id, SupportStatus.SUPPORTED)
    assert json.loads(verdict.verification_notes)["failures"] == []
    assert _actions(harness)[-3:] == [
        AuditAction.TAX_QUESTION_ASKED,
        AuditAction.EVIDENCE_RETRIEVED,
        AuditAction.TAX_QUESTION_ANSWERED,
    ]
    (job,) = harness.store.state.jobs.values()
    assert job.status is JobStatus.SUCCEEDED


async def test_the_question_is_masked_before_anything_reads_it_and_the_sealed_copy_destroyed(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    raw = "My CNIC is 35202-1234567-1. Who deducts the tax on my salary?"
    masked = "My CNIC is [CNIC]. Who deducts the tax on my salary?"
    stores.ask(masked, WEIGHTS)
    _supported(m5)

    query = await m5.ask(user, raw)

    assert query.question_text == masked
    assert (query.sealed_question, query.wrapped_key) == (None, None)
    sent = [*m5.llm.prompts, *(t for call in stores.embeddings.calls for t in call)]
    assert sent
    assert all("35202" not in text for text in sent)
    assert all("35202" not in json.dumps(e.details) for e in harness.store.state.audit)


async def test_a_tax_question_with_no_relevant_law_is_out_of_scope_and_is_never_drafted(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    m5.llm.queue("kind", {"kind": "tax_law", "reply": ""})
    question = "What is the capital of France?"

    query = await m5.ask(user, question)

    assert (query.outcome, query.support_status, query.answer_text) == (
        QueryOutcome.OUT_OF_SCOPE,
        None,
        None,
    )
    assert query.escalation_payload is not None
    assert query.escalation_payload["reason"] == "no_relevant_evidence"
    assert query.escalation_payload["question"] == question
    assert not any("<claim" in p or "Answer the question" in p for p in m5.llm.prompts)
    assert _actions(harness)[-1] is AuditAction.TAX_QUESTION_ESCALATED


async def test_a_greeting_gets_a_general_reply_that_claims_no_law(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    m5.llm.queue("kind", {"kind": "general", "reply": "Hello! Ask me anything about your tax."})

    # Not fixed small talk, so it reaches the model's general reply.
    query = await m5.ask(user, "hello, what is the weather like in Lahore today?")

    assert (query.outcome, query.support_status, query.answer_text, query.citations) == (
        QueryOutcome.GENERAL_REPLY,
        None,
        "Hello! Ask me anything about your tax.",
        (),
    )
    assert query.escalation_payload is None
    assert _actions(harness)[-1] is AuditAction.TAX_QUESTION_ANSWERED


async def test_a_general_reply_that_states_a_tax_figure_escalates_instead(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    m5.llm.queue("kind", {"kind": "general", "reply": "Salaries above 1.2M pay 11%."})

    query = await m5.ask(user, "tell me something")

    assert (query.outcome, query.answer_text) == (QueryOutcome.OUT_OF_SCOPE, None)


async def test_without_a_model_a_message_with_no_law_is_still_out_of_scope(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)

    query = await m5.ask(user, "What is the capital of France?")

    assert query.outcome is QueryOutcome.OUT_OF_SCOPE


async def test_a_year_no_knowledge_base_covers_is_declined_with_the_reason(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    stores.ask(WHO, WEIGHTS)

    query = await m5.ask(user, WHO, tax_year=2022)

    assert query.outcome is QueryOutcome.OUT_OF_SCOPE
    assert query.escalation_payload is not None
    assert query.escalation_payload["reason"] == "date_outside_coverage"
    assert query.effective_date == date(2022, 6, 30)


async def test_with_no_model_the_evidence_is_shown_without_an_explanation(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    stores.ask(WHO, WEIGHTS)
    m5.llm.unavailable = True

    query = await m5.ask(user, WHO)

    assert (query.outcome, query.answer_text, query.support_status) == (
        QueryOutcome.EVIDENCE_ONLY,
        None,
        None,
    )
    assert m5.evidence_versions(query.citations) == _retrieved(harness)
    assert harness.store.state.tax.verifications == []


async def test_an_unsupported_claim_escalates_with_the_evidence_and_a_case_summary(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    stores.ask(WHO, WEIGHTS)
    m5.llm.queue("answer", draft_reply("Nobody deducts it.", CLAIM))
    m5.llm.queue("answers", answers_reply("The person paying the salary, at payment."))
    m5.llm.queue("verdicts", verdicts_reply(False))

    query = await m5.ask(user, WHO)

    assert (query.outcome, query.support_status, query.answer_text) == (
        QueryOutcome.ESCALATED_UNSUPPORTED,
        SupportStatus.ESCALATED,
        None,
    )
    assert query.confidence == 0.0
    payload = query.escalation_payload
    assert payload is not None
    assert payload["reason"] == "claims_not_supported"
    assert payload["failures"] == ["claims_not_verified", "low_confidence"]
    assert [e["provision_version"] for e in payload["evidence"]] == _retrieved(harness)
    assert m5.evidence_versions(query.citations) == _retrieved(harness)
    (verdict,) = harness.store.state.tax.verifications
    assert verdict.support_status is SupportStatus.ESCALATED


async def test_a_verified_answer_under_degraded_retrieval_says_so(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    stores.embeddings.fail = True
    _supported(m5)

    query = await m5.ask(user, WHO)

    assert (query.outcome, query.retrieval_mode, query.confidence) == (
        QueryOutcome.DEGRADED_RETRIEVAL,
        RetrievalMode.DEGRADED_NO_VECTOR,
        0.85,
    )
    assert query.support_status is SupportStatus.SUPPORTED


async def test_a_follow_up_sees_the_earlier_turns_of_its_conversation(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    stores.ask(WHO, WEIGHTS)
    _supported(m5)
    first = await m5.ask(user, WHO)
    stores.ask("And when must it be paid?", WEIGHTS)
    m5.llm.unavailable = True

    second = await m5.ask(user, "And when must it be paid?", conversation_id=first.conversation_id)

    assert second.conversation_id == first.conversation_id
    follow_up_prompt = m5.llm.prompts[-1]
    assert f"Q: {WHO}" in follow_up_prompt
    assert f"A: {ANSWER}" in follow_up_prompt


async def test_an_unanswered_turn_is_given_as_unanswered(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    first = await m5.ask(user, "What is the capital of France?")
    stores.ask(WHO, WEIGHTS)
    m5.llm.unavailable = True

    await m5.ask(user, WHO, conversation_id=first.conversation_id)

    assert f"A: {UNANSWERED_TURN}" in m5.llm.prompts[-1]


async def test_a_question_asking_for_a_figure_offers_the_calculation(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    text = "How much tax will I pay on my salary?"
    stores.ask(text, {"ITO2001-SCH1-P1-DIV1-CL2-TY2027": 0.6, "salaried_individual_rates": 0.5})
    m5.llm.unavailable = True

    query = await m5.ask(user, text)

    assert query.wants_calculation is True


async def test_masking_that_keeps_failing_fails_the_question_and_keeps_nothing_sealed(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores, masker=PatternMasker(failures=3))
    asked = await m5.questions.ask(user.user_id, WHO)

    outcomes = [(await m5.run_question()).outcome for _ in range(3)]

    assert outcomes == [RunOutcome.RETRY, RunOutcome.RETRY, RunOutcome.GAVE_UP]
    query = m5.query(asked.query_id)
    assert (query.status, query.failure_reason) == (RunStatus.FAILED, MASKING_FAILED)
    assert (query.sealed_question, query.wrapped_key, query.question_text) == (None, None, None)
    assert _actions(harness)[-1] is AuditAction.TAX_QUESTION_FAILED
    assert m5.llm.prompts == []


async def test_a_question_deleted_meanwhile_just_ends_its_job(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    asked = await m5.questions.ask(user.user_id, WHO)
    del harness.store.state.tax.queries[asked.query_id]

    assert (await m5.run_question()).outcome is RunOutcome.SKIPPED
    (job,) = harness.store.state.jobs.values()
    assert job.status is JobStatus.FAILED


async def test_a_finished_job_is_not_run_again(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    await m5.ask(user, "What is the capital of France?")

    assert (await m5.run_question()).outcome is RunOutcome.SKIPPED


async def test_with_both_stores_down_the_question_is_retried_then_failed(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    stores.embeddings.fail = True
    stores.graph.fail = True
    asked = await m5.questions.ask(user.user_id, WHO)

    outcomes = [(await m5.run_question()).outcome for _ in range(3)]

    assert outcomes[-1] is RunOutcome.GAVE_UP
    query = m5.query(asked.query_id)
    assert (query.status, query.failure_reason) == (RunStatus.FAILED, "retrieval_unavailable")
    assert query.question_text is not None


DEMO = {
    QueryLanguage.EN: "How is income tax on my salary worked out, and who deducts it?",
    QueryLanguage.UR: "میری تنخواہ پر انکم ٹیکس کیسے لگتا ہے، اور اسے کون منہا کرتا ہے؟",
    QueryLanguage.ROMAN_UR: (
        "Meri tankhwah par income tax kaise lagta hai, aur isay kaun kaat ta hai?"
    ),
}


async def test_one_question_in_three_languages_cites_the_same_law_with_the_same_verdict(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    english = DEMO[QueryLanguage.EN]
    stores.ask(english, WEIGHTS)
    outcomes = []
    for language, question in DEMO.items():
        if language is not QueryLanguage.EN:
            m5.llm.queue("english", {"english": english})
        m5.llm.queue("answer", draft_reply("Jawab", CLAIM))
        m5.llm.queue("answers", answers_reply("The person paying the salary, at payment."))
        m5.llm.queue("verdicts", verdicts_reply(True))

        query = await m5.ask(user, question, tax_year=2026)

        assert (query.language, query.question_english) == (language, english)
        outcomes.append((m5.evidence_versions(query.citations), query.support_status))
        assert f"<question>{english}</question>" in m5.llm.prompts[-3]

    assert outcomes[0] == outcomes[1] == outcomes[2]
    assert outcomes[0][1] is SupportStatus.SUPPORTED
    embedded = {text for call in stores.embeddings.calls for text in call}
    assert embedded == {english}


async def test_without_a_model_an_urdu_question_is_searched_as_asked(
    harness: Harness, stores: Stores, user: User
) -> None:
    m5 = ReasoningHarness(harness, stores)
    question = DEMO[QueryLanguage.ROMAN_UR]
    stores.ask(question, WEIGHTS)
    m5.llm.unavailable = True

    query = await m5.ask(user, question)

    assert (query.outcome, query.question_english) == (QueryOutcome.EVIDENCE_ONLY, question)
    assert query.citations
