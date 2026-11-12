"""Tax questions, calculations, citations and verification results against real PostgreSQL."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4, uuid5

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from finbot.domain.enums import (
    CalculationOutcome,
    ConversationItemKind,
    EffectiveDateSource,
    KnowledgeBaseStatus,
    QueryLanguage,
    QueryOutcome,
    RetrievalMode,
    RunStatus,
    SupportStatus,
    UserRole,
)
from finbot.domain.models.knowledge_base import (
    EvidenceRecord,
    KnowledgeBaseVersion,
    evidence_id_for,
)
from finbot.domain.models.tax import (
    CalculationResult,
    CalculationStep,
    Conversation,
    ConversationItem,
    QueryResult,
    TaxCalculation,
    TaxQuery,
    VerificationResult,
)
from finbot.domain.models.user import User
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork

pytestmark = pytest.mark.integration

NOW = datetime(2026, 10, 19, 9, 0, tzinfo=UTC)
SessionFactory = async_sessionmaker[AsyncSession]


async def _setup(session_factory: SessionFactory) -> tuple[UUID, list[UUID]]:
    user = User(
        uuid4(), "Tax Test", f"tax.{uuid4().hex}@example.test", "$2b$04$h", UserRole.CITIZEN, NOW
    )
    version = KnowledgeBaseVersion(
        uuid4(),
        "kb",
        KnowledgeBaseStatus.DRAFT,
        date(2025, 7, 1),
        date(2027, 6, 30),
        "0" * 64,
        "m@1",
        2,
        NOW,
    )
    records = [
        EvidenceRecord(
            evidence_id_for(version.version_id, name),
            version.version_id,
            name,
            "ITO",
            name,
            date(2025, 7, 1),
            "https://example.test",
            "text",
        )
        for name in ("A", "B")
    ]
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.users.add(user)
        await unit.tax.add_conversation(
            Conversation(_conversation_of(user.user_id), user.user_id, NOW, NOW)
        )
        await unit.knowledge_base.add_version(version)
        await unit.knowledge_base.record_evidence(records)
        await unit.commit()
    return user.user_id, [r.evidence_id for r in records]


def _conversation_of(user_id: UUID) -> UUID:
    """Each test user's one conversation: questions must belong to a stored one."""
    return uuid5(user_id, "conversation")


def _query(user_id: UUID) -> TaxQuery:
    return TaxQuery(
        uuid4(),
        user_id,
        _conversation_of(user_id),
        "How is [NAME]'s salary taxed?",
        RunStatus.QUEUED,
        NOW,
    )


def _answered(evidence: list[UUID]) -> QueryResult:
    return QueryResult(
        language=QueryLanguage.EN,
        outcome=QueryOutcome.ANSWERED,
        tax_year=2026,
        answer_text="Salary is taxed under the head Salary [1].",
        confidence=0.9,
        support_status=SupportStatus.SUPPORTED,
        effective_date=date(2026, 6, 30),
        effective_date_source=EffectiveDateSource.SELECTED_TAX_YEAR,
        retrieval_mode=RetrievalMode.FULL,
        citations=(evidence[1], evidence[0]),
    )


async def test_a_question_is_stored_answered_and_read_back_with_its_citations_in_order(
    session_factory: SessionFactory,
) -> None:
    user_id, evidence = await _setup(session_factory)
    query = _query(user_id)
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.tax.add_query(query)
        await unit.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.tax.save_query(query.started().completed(NOW, _answered(evidence)))
        await unit.tax.add_verification(
            VerificationResult(
                uuid4(),
                SupportStatus.SUPPORTED,
                "2/2 claims verified",
                NOW,
                query_id=query.query_id,
            )
        )
        await unit.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        stored = await unit.tax.get_query(query.query_id)
        listed = await unit.tax.list_queries(user_id, conversation_id=query.conversation_id)
    assert stored is not None
    assert stored.citations == (evidence[1], evidence[0])
    assert (stored.outcome, stored.support_status, stored.confidence) == (
        QueryOutcome.ANSWERED,
        SupportStatus.SUPPORTED,
        0.9,
    )
    assert [q.query_id for q in listed] == [query.query_id]


async def test_a_sealed_question_is_kept_until_masking_and_never_beside_the_masked_one(
    session_factory: SessionFactory,
) -> None:
    user_id, _ = await _setup(session_factory)
    sealed = replace(
        _query(user_id), question_text=None, sealed_question=b"sealed", wrapped_key=b"key"
    )
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.tax.add_query(sealed)
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        stored = await unit.tax.get_query(sealed.query_id)
        assert stored is not None
        assert (stored.sealed_question, stored.wrapped_key) == (b"sealed", b"key")
        await unit.tax.save_query(stored.started().masked("How is [NAME]'s salary taxed?"))
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        masked = await unit.tax.get_query(sealed.query_id)
    assert masked is not None
    assert (masked.sealed_question, masked.wrapped_key) == (None, None)

    with pytest.raises(IntegrityError, match="sealed_until_masked"):
        async with SqlAlchemyUnitOfWork(session_factory) as unit:
            await unit.tax.save_query(replace(masked, sealed_question=b"s", wrapped_key=b"k"))


async def test_an_answer_cannot_be_stored_unless_it_was_verified(
    session_factory: SessionFactory,
) -> None:
    user_id, evidence = await _setup(session_factory)
    query = _query(user_id)
    # The domain refuses this too; the database is the last line, so bypass the domain.
    unverified = replace(
        query.completed(NOW, _answered(evidence)), support_status=SupportStatus.ESCALATED
    )

    with pytest.raises(IntegrityError, match="only_verified_answers"):
        async with SqlAlchemyUnitOfWork(session_factory) as unit:
            await unit.tax.add_query(unverified)


async def test_a_verification_result_needs_exactly_one_subject(
    session_factory: SessionFactory,
) -> None:
    await _setup(session_factory)

    with pytest.raises(IntegrityError, match="exactly_one_subject"):
        async with SqlAlchemyUnitOfWork(session_factory) as unit:
            await unit._require_session().execute(
                text(
                    "INSERT INTO verification_results"
                    " (result_id, support_status, verification_notes, verified_at)"
                    " VALUES (:id, 'ESCALATED', 'x', now())"
                ),
                {"id": uuid4()},
            )


async def test_a_citation_must_point_at_stored_evidence(session_factory: SessionFactory) -> None:
    user_id, _ = await _setup(session_factory)
    query = replace(_query(user_id), citations=(uuid4(),))

    with pytest.raises(IntegrityError, match="retrieved_evidence"):
        async with SqlAlchemyUnitOfWork(session_factory) as unit:
            await unit.tax.add_query(query)


async def test_a_calculation_keeps_its_rule_version_inputs_steps_and_result(
    session_factory: SessionFactory,
) -> None:
    user_id, evidence = await _setup(session_factory)
    calculation = TaxCalculation(
        uuid4(),
        user_id,
        "salary_tax",
        2027,
        {"taxable_income": "3600000.00"},
        RunStatus.QUEUED,
        NOW,
    )
    result = CalculationResult(
        outcome=CalculationOutcome.UNEXPLAINED,
        effective_date=date(2027, 6, 30),
        rule_version="ty2027_v1",
        result=Decimal("416000.00"),
        steps=(CalculationStep("Income tax for the year", Decimal("416000.00")),),
        citations=(evidence[0],),
    )
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.tax.add_calculation(calculation)
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.tax.save_calculation(calculation.started().completed(NOW, result))
        await unit.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        stored = await unit.tax.get_calculation(calculation.calculation_id)
        listed = await unit.tax.list_calculations(user_id)
    assert stored is not None
    assert (stored.rule_version, stored.result, stored.citations) == (
        "ty2027_v1",
        Decimal("416000.00"),
        (evidence[0],),
    )
    assert stored.steps == result.steps
    assert [c.calculation_id for c in listed] == [calculation.calculation_id]


async def test_a_calculated_outcome_needs_a_result_and_a_rule_version(
    session_factory: SessionFactory,
) -> None:
    user_id, _ = await _setup(session_factory)
    calculation = TaxCalculation(uuid4(), user_id, "salary_tax", 2027, {}, RunStatus.QUEUED, NOW)
    broken = CalculationResult(
        outcome=CalculationOutcome.CALCULATED, effective_date=date(2027, 6, 30)
    )

    with pytest.raises(IntegrityError, match="calculated_has_result_and_version"):
        async with SqlAlchemyUnitOfWork(session_factory) as unit:
            await unit.tax.add_calculation(calculation.completed(NOW, broken))


async def test_deleting_a_users_tax_data_takes_citations_and_verdicts_with_it(
    session_factory: SessionFactory,
) -> None:
    user_id, evidence = await _setup(session_factory)
    query = _query(user_id).completed(NOW, _answered(evidence))
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.tax.add_query(query)
        await unit.tax.add_verification(
            VerificationResult(uuid4(), SupportStatus.SUPPORTED, "ok", NOW, query_id=query.query_id)
        )
        await unit.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        counts = await unit.tax.delete_for_user(user_id)
        await unit.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        left = (
            await unit._require_session().execute(
                text("SELECT count(*) FROM verification_results WHERE query_id = :q"),
                {"q": query.query_id},
            )
        ).scalar_one()
        assert await unit.tax.get_query(query.query_id) is None
    assert counts == (1, 0)
    assert left == 0


async def test_saving_an_unknown_question_or_calculation_fails(
    session_factory: SessionFactory,
) -> None:
    user_id, _ = await _setup(session_factory)

    with pytest.raises(LookupError):
        async with SqlAlchemyUnitOfWork(session_factory) as unit:
            await unit.tax.save_query(_query(user_id))
    with pytest.raises(LookupError):
        async with SqlAlchemyUnitOfWork(session_factory) as unit:
            await unit.tax.save_calculation(
                TaxCalculation(uuid4(), user_id, "salary_tax", 2027, {}, RunStatus.QUEUED, NOW)
            )


async def test_a_conversations_items_are_linked_once_and_go_with_the_users_data(
    session_factory: SessionFactory,
) -> None:
    user_id, _ = await _setup(session_factory)
    later = Conversation(uuid4(), user_id, NOW, NOW + timedelta(minutes=5))
    subject = uuid4()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.tax.add_conversation(later)
        for _ in range(2):
            await unit.tax.add_item(
                ConversationItem(
                    uuid4(), later.conversation_id, ConversationItemKind.DOCUMENT, subject, NOW
                )
            )
        await unit.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        items = await unit.tax.list_items(later.conversation_id)
        history = await unit.tax.list_conversations(user_id)
        mine = await unit.tax.list_items_for_user(user_id)
    assert [(i.kind, i.subject_id) for i in items] == [(ConversationItemKind.DOCUMENT, subject)]
    assert [c.conversation_id for c in history] == [
        later.conversation_id,
        _conversation_of(user_id),
    ]
    assert len(mine) == 1

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.tax.delete_for_user(user_id)
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        assert await unit.tax.list_conversations(user_id) == []
        assert await unit.tax.list_items(later.conversation_id) == []


async def test_a_renamed_conversation_keeps_its_title_and_deleting_it_takes_its_questions(
    session_factory: SessionFactory,
) -> None:
    user_id, _ = await _setup(session_factory)
    conversation_id = _conversation_of(user_id)
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.tax.add_query(_query(user_id))
        found = await unit.tax.get_conversation(conversation_id)
        assert found is not None
        await unit.tax.save_conversation(found.renamed("My 2026 return"))
        await unit.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        reread = await unit.tax.get_conversation(conversation_id)
        assert reread is not None
        assert reread.title == "My 2026 return"
        await unit.tax.delete_conversation(conversation_id)
        await unit.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        assert await unit.tax.get_conversation(conversation_id) is None
        assert await unit.tax.list_queries(user_id) == []


async def test_a_general_reply_is_stored_without_a_verdict_but_never_with_one(
    session_factory: SessionFactory,
) -> None:
    user_id, _ = await _setup(session_factory)
    general = QueryResult(
        language=QueryLanguage.EN, outcome=QueryOutcome.GENERAL_REPLY, answer_text="Hello!"
    )
    stored = _query(user_id).completed(NOW, general)
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.tax.add_query(stored)
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        reread = await unit.tax.get_query(stored.query_id)
    assert reread is not None
    assert (reread.outcome, reread.answer_text) == (QueryOutcome.GENERAL_REPLY, "Hello!")

    # A general reply claiming a verdict would pass as verified; the database refuses it.
    claimed = replace(
        _query(user_id).completed(NOW, general), support_status=SupportStatus.SUPPORTED
    )
    with pytest.raises(IntegrityError, match="only_verified_answers"):
        async with SqlAlchemyUnitOfWork(session_factory) as unit:
            await unit.tax.add_query(claimed)
