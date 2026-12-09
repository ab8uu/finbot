"""UC-10 step 1 and UC-11 steps 1-6: asking, offering and requesting, checked at once."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest

from finbot.application.tax_calculation_service import SalaryTaxRequest
from finbot.application.tax_consent_participant import TaxConsentParticipant
from finbot.domain.enums import (
    AuditAction,
    DocumentStatus,
    DocumentType,
    FieldProtection,
    JobType,
    QueryLanguage,
    QueryOutcome,
    RunStatus,
)
from finbot.domain.exceptions import (
    FieldValidationError,
    TaxCalculationNotFoundError,
    TaxQueryNotFoundError,
)
from finbot.domain.models.document import FinancialDocument
from finbot.domain.models.extracted_field import ExtractedField, PlainValue
from finbot.domain.models.tax import question_context
from finbot.domain.models.user import User
from tests.fakes.harness import Harness, build_harness
from tests.fakes.reasoning import ReasoningHarness
from tests.unit.services.retrieval.knowledge_base import Stores, loaded_stores


@pytest.fixture
async def m5() -> ReasoningHarness:
    stores: Stores = await loaded_stores()
    return ReasoningHarness(build_harness(), stores)


@pytest.fixture
async def user(m5: ReasoningHarness) -> User:
    return await m5.harness.register_verified()


async def test_a_question_is_stored_only_sealed_and_queued(
    m5: ReasoningHarness, user: User
) -> None:
    harness = m5.harness

    query = await m5.questions.ask(user.user_id, "  Who deducts my tax?  ", tax_year=2026)

    stored = m5.query(query.query_id)
    assert (stored.question_text, stored.status, stored.tax_year) == (None, RunStatus.QUEUED, 2026)
    assert stored.sealed_question is not None
    assert stored.wrapped_key is not None
    assert b"deducts" not in stored.sealed_question
    opened = harness.cipher.decrypt(
        harness.cipher.unwrap(stored.wrapped_key),
        stored.sealed_question,
        context=question_context(query.query_id),
    )
    assert opened == b"Who deducts my tax?"
    (job,) = harness.store.state.jobs.values()
    assert (job.job_type, job.subject_id) == (JobType.TAX_QUERY, query.query_id)
    assert harness.job_queue.questions == [job.job_id]
    assert harness.store.state.audit[-1].action is AuditAction.TAX_QUESTION_ASKED


async def test_a_greeting_is_answered_at_once_without_a_job(
    m5: ReasoningHarness, user: User
) -> None:
    query = await m5.questions.ask(user.user_id, "Assalam o Alaikum!")

    stored = m5.query(query.query_id)
    assert (stored.status, stored.outcome) == (RunStatus.COMPLETED, QueryOutcome.GENERAL_REPLY)
    assert stored.language is QueryLanguage.ROMAN_UR
    assert "FinBot" in (stored.answer_text or "")
    assert m5.harness.store.state.jobs == {}
    assert m5.harness.job_queue.questions == []


async def test_a_question_survives_a_queue_outage_for_the_sweep_to_pick_up(
    m5: ReasoningHarness, user: User
) -> None:
    m5.harness.job_queue.is_unavailable = True

    query = await m5.questions.ask(user.user_id, "Who deducts my tax?")

    assert m5.query(query.query_id).status is RunStatus.QUEUED


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"question": " "}, "question"),
        ({"tax_year": 1999}, "tax_year"),
        ({"conversation_id": uuid4()}, "conversation_id"),
    ],
)
async def test_a_bad_question_is_refused_next_to_its_field(
    m5: ReasoningHarness, user: User, changes: dict[str, object], field: str
) -> None:
    arguments: dict[str, object] = {"question": "Who deducts my tax?"}
    arguments.update(changes)
    question = str(arguments.pop("question"))

    with pytest.raises(FieldValidationError) as refused:
        await m5.questions.ask(user.user_id, question, **arguments)  # type: ignore[arg-type]

    assert refused.value.field == field
    assert m5.harness.store.state.tax.queries == {}


async def test_another_users_question_or_conversation_answers_like_a_missing_one(
    m5: ReasoningHarness, user: User
) -> None:
    other = await m5.harness.register_verified("other@example.test")
    query = await m5.questions.ask(user.user_id, "Who deducts my tax?")

    with pytest.raises(TaxQueryNotFoundError):
        await m5.questions.get(other.user_id, query.query_id)
    with pytest.raises(TaxQueryNotFoundError):
        await m5.questions.conversation(other.user_id, query.conversation_id)
    with pytest.raises(FieldValidationError):
        await m5.questions.ask(other.user_id, "And then?", conversation_id=query.conversation_id)


async def test_a_conversation_reads_oldest_first_with_its_evidence(
    m5: ReasoningHarness, user: User
) -> None:
    m5.llm.unavailable = True
    text = "Who deducts the tax on my salary?"
    m5.stores.ask(text, {"ITO2001-S149-1-SALARY-WITHHOLDING": 0.6, "salary_withholding": 0.5})
    first = await m5.ask(user, text)
    m5.harness.clock.advance(timedelta(minutes=1))
    second = await m5.ask(user, text, conversation_id=first.conversation_id)

    views = await m5.questions.conversation(user.user_id, first.conversation_id)
    single = await m5.questions.get(user.user_id, second.query_id)

    assert [v.query.query_id for v in views] == [first.query_id, second.query_id]
    assert [r.evidence_id for r in single.evidence] == list(second.citations)
    assert [q.query_id for q in await m5.questions.recent(user.user_id)] == [
        second.query_id,
        first.query_id,
    ]


async def test_a_calculation_is_queued_with_its_inputs_stored_reproducibly(
    m5: ReasoningHarness, user: User
) -> None:
    calculation = await m5.calculations.request(
        user.user_id, SalaryTaxRequest(2026, Decimal("3600000.50"), True, Decimal(0))
    )

    assert calculation.input_values == {
        "taxable_income": "3600000.50",
        "salary_exceeds_75_percent": "yes",
        "tax_already_deducted": "0",
    }
    (job,) = m5.harness.store.state.jobs.values()
    assert job.job_type is JobType.TAX_CALCULATION
    assert m5.harness.job_queue.calculations == [job.job_id]


@pytest.mark.parametrize(
    ("request_", "field", "reason"),
    [
        (SalaryTaxRequest(2026, Decimal(-1), True), "taxable_income", "negative"),
        (SalaryTaxRequest(2026, Decimal("1.001"), True), "taxable_income", "too_many_decimals"),
        (SalaryTaxRequest(2026, Decimal(10) ** 14, True), "taxable_income", "too_large"),
        (
            SalaryTaxRequest(2026, Decimal(1), True, Decimal(-5)),
            "tax_already_deducted",
            "negative",
        ),
        (SalaryTaxRequest(1999, Decimal(1), True), "tax_year", "unsupported_tax_year"),
        (SalaryTaxRequest(2026, Decimal(1), True, rule_id="vat"), "rule_id", "unknown_calculation"),
    ],
)
async def test_an_invalid_input_is_refused_next_to_its_field(
    m5: ReasoningHarness, user: User, request_: SalaryTaxRequest, field: str, reason: str
) -> None:
    with pytest.raises(FieldValidationError) as refused:
        await m5.calculations.request(user.user_id, request_)

    assert (refused.value.field, refused.value.reasons) == (field, [reason])
    assert m5.harness.store.state.tax.calculations == {}


async def test_the_offer_lists_the_tested_years_and_prefills_from_a_confirmed_certificate(
    m5: ReasoningHarness, user: User
) -> None:
    document = FinancialDocument(
        uuid4(),
        user.user_id,
        DocumentType.SALARY_CERTIFICATE,
        2026,
        "application/pdf",
        DocumentStatus.EXTRACTED,
        m5.harness.clock.now(),
        None,
        None,
    )
    m5.harness.store.state.documents[document.document_id] = document
    m5.harness.store.state.fields[document.document_id] = [
        ExtractedField(
            uuid4(),
            document.document_id,
            name,
            FieldProtection.PLAIN,
            PlainValue(value),
            0.99,
        )
        for name, value in (
            ("total_gross_salary", "3600000.00"),
            ("total_tax_deducted", "466000.00"),
            ("employer_name", "Acme"),
        )
    ]

    (offer,) = await m5.calculations.offers(user.user_id, 2026)
    (no_year,) = await m5.calculations.offers(user.user_id)
    (other_year,) = await m5.calculations.offers(user.user_id, 2027)

    assert (offer.kind.rule_id, offer.tax_years) == ("salary_tax", (2023, 2024, 2025, 2026, 2027))
    assert offer.prefill is not None
    assert offer.prefill.document_id == document.document_id
    assert offer.prefill.values == {
        "taxable_income": "3600000.00",
        "tax_already_deducted": "466000.00",
    }
    assert (no_year.prefill, other_year.prefill) == (None, None)


async def test_another_users_calculation_answers_like_a_missing_one(
    m5: ReasoningHarness, user: User
) -> None:
    other = await m5.harness.register_verified("other@example.test")
    calculation = await m5.calculations.request(
        user.user_id, SalaryTaxRequest(2026, Decimal(1), True)
    )

    with pytest.raises(TaxCalculationNotFoundError):
        await m5.calculations.get(other.user_id, calculation.calculation_id)
    assert (await m5.calculations.get(user.user_id, calculation.calculation_id)).evidence == ()
    assert [c.calculation_id for c in await m5.calculations.recent(user.user_id)] == [
        calculation.calculation_id
    ]


async def test_withdrawing_consent_deletes_every_question_and_calculation(
    m5: ReasoningHarness, user: User
) -> None:
    harness: Harness = m5.harness
    await m5.questions.ask(user.user_id, "Who deducts my tax?")
    await m5.calculations.request(user.user_id, SalaryTaxRequest(2026, Decimal(1), True))
    participant = TaxConsentParticipant()

    async with harness.unit_of_work() as unit:
        assert await participant.count_affected(user.user_id, unit) == 2
        assert await participant.withdraw(user.user_id, unit, harness.clock.now()) == 2
        await unit.commit()
    async with harness.unit_of_work() as unit:
        assert await participant.withdraw(user.user_id, unit, harness.clock.now()) == 0

    assert (harness.store.state.tax.queries, harness.store.state.tax.calculations) == ({}, {})
    cleared = [e for e in harness.store.state.audit if e.action is AuditAction.TAX_CONTENT_CLEARED]
    assert [e.details["questions"] for e in cleared] == [1]
