"""UC-10 and UC-11 end to end against real PostgreSQL.

The knowledge stores are the in-memory ones loaded with the real corpus, the
masker is the pattern masker and the model is scripted: Qdrant, Neo4j and
the real models have their own suites. Everything else - services, graphs,
runners, repositories, constraints, citations, encryption - is production code.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from finbot.application.tax_calculation_service import SalaryTaxRequest, TaxCalculationService
from finbot.application.tax_consent_participant import TaxConsentParticipant
from finbot.application.tax_question_service import TaxQuestionService
from finbot.domain.enums import (
    CalculationOutcome,
    KnowledgeBaseStatus,
    QueryOutcome,
    SupportStatus,
    UserRole,
)
from finbot.domain.models.knowledge_base import KnowledgeBaseVersion
from finbot.domain.models.user import User
from finbot.infrastructure.clock import SystemClock
from finbot.infrastructure.crypto.envelope_cipher import AesGcmEnvelopeCipher
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork
from finbot.orchestration.evidence_retrieval import EvidenceRetrieval
from finbot.orchestration.nodes.reasoning.dependencies import ReasoningDependencies
from finbot.orchestration.reasoning_graph import build_calculation_graph, build_question_graph
from finbot.orchestration.reasoning_runner import CalculationRunner, QuestionRunner
from finbot.services.reasoning.explanation_drafter import ExplanationDrafter
from finbot.services.reasoning.general_replier import GeneralReplier
from finbot.services.reasoning.question_translator import QuestionTranslator
from finbot.services.reasoning.rule_registry import RuleRegistry
from finbot.services.verification.verification_service import VerificationService
from tests.fakes.document_fakes import RecordingJobQueue
from tests.fakes.ingestion import PatternMasker
from tests.fakes.llm import ScriptedLlm, answers_reply, draft_reply, verdicts_reply
from tests.unit.services.retrieval.knowledge_base import CORPUS, Stores, loaded_stores

pytestmark = pytest.mark.integration

SessionFactory = async_sessionmaker[AsyncSession]
MODEL = "scripted@1"
WHO = "My CNIC is 35202-1234567-1. Who deducts the tax on my salary?"
MASKED = "My CNIC is [CNIC]. Who deducts the tax on my salary?"


class Flow:
    """The M5 services and runners over one real database."""

    def __init__(self, session_factory: SessionFactory, stores: Stores) -> None:
        def unit_of_work() -> SqlAlchemyUnitOfWork:
            return SqlAlchemyUnitOfWork(session_factory)

        self.unit_of_work = unit_of_work
        self.queue = RecordingJobQueue()
        self.llm = ScriptedLlm()
        cipher, clock, rules = AesGcmEnvelopeCipher(b"k" * 32), SystemClock(), RuleRegistry()
        self.questions = TaxQuestionService(
            unit_of_work=unit_of_work, cipher=cipher, job_queue=self.queue, clock=clock
        )
        self.calculations = TaxCalculationService(
            unit_of_work=unit_of_work, job_queue=self.queue, clock=clock, rules=rules
        )
        dependencies = ReasoningDependencies(
            unit_of_work=unit_of_work,
            cipher=cipher,
            masker=PatternMasker(),
            retrieval=EvidenceRetrieval(
                unit_of_work, stores.retriever, clock, embedding_model=MODEL
            ),
            translator=QuestionTranslator(self.llm),
            drafter=ExplanationDrafter(self.llm),
            general=GeneralReplier(self.llm),
            verifier=VerificationService(self.llm),
            rules=rules,
            clock=clock,
        )
        self.question_runner = QuestionRunner(dependencies, build_question_graph(dependencies))
        self.calculation_runner = CalculationRunner(
            dependencies, build_calculation_graph(dependencies)
        )


async def _setup(session_factory: SessionFactory, stores: Stores) -> User:
    now = datetime.now(UTC)
    user = User(
        uuid4(), "Tax Flow", f"flow.{uuid4().hex}@example.test", "$2b$04$h", UserRole.CITIZEN, now
    )
    version = KnowledgeBaseVersion(
        stores.knowledge_base,
        CORPUS.label,
        KnowledgeBaseStatus.DRAFT,
        CORPUS.coverage_start,
        CORPUS.coverage_end,
        CORPUS.digest,
        MODEL,
        len(CORPUS.versions),
        now,
    )
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.users.add(user)
        await unit.knowledge_base.add_version(version)
        current = await unit.knowledge_base.active_version()
        if current is not None:
            await unit.knowledge_base.save_version(current.retired())
        await unit.knowledge_base.save_version(version.activated(now))
        await unit.commit()
    return user


async def test_a_question_and_a_calculation_are_answered_stored_and_deleted_on_withdrawal(
    session_factory: SessionFactory,
) -> None:
    stores = await loaded_stores()
    stores.ask(MASKED, {"ITO2001-S149-1-SALARY-WITHHOLDING": 0.6, "salary_withholding": 0.5})
    flow = Flow(session_factory, stores)
    user = await _setup(session_factory, stores)
    flow.llm.queue("answer", draft_reply("Your employer.", ("Employers deduct.", ["E1"], "Who?")))
    flow.llm.queue("answers", answers_reply("The employer."))
    flow.llm.queue("verdicts", verdicts_reply(True))

    asked = await flow.questions.ask(user.user_id, WHO, tax_year=2026)
    await flow.question_runner.run(flow.queue.questions[-1])
    flow.llm.unavailable = True
    requested = await flow.calculations.request(
        user.user_id, SalaryTaxRequest(2026, Decimal(3_600_000), True)
    )
    await flow.calculation_runner.run(flow.queue.calculations[-1])

    view = await flow.questions.get(user.user_id, asked.query_id)
    query = view.query
    assert (query.outcome, query.support_status, query.question_text) == (
        QueryOutcome.ANSWERED,
        SupportStatus.SUPPORTED,
        MASKED,
    )
    assert [record.evidence_id for record in view.evidence] == list(query.citations)
    assert view.evidence
    calculation = (await flow.calculations.get(user.user_id, requested.calculation_id)).calculation
    assert (calculation.outcome, calculation.result) == (
        CalculationOutcome.UNEXPLAINED,
        Decimal("466000.00"),
    )
    async with flow.unit_of_work() as unit:
        session = unit._require_session()
        stored = (
            await session.execute(
                text("SELECT question_text, sealed_question FROM tax_queries WHERE query_id = :q"),
                {"q": asked.query_id},
            )
        ).one()
        verdicts = (
            await session.execute(
                text("SELECT count(*) FROM verification_results WHERE query_id = :q"),
                {"q": asked.query_id},
            )
        ).scalar_one()
    assert (stored.question_text, stored.sealed_question, verdicts) == (MASKED, None, 1)

    async with flow.unit_of_work() as unit:
        assert await TaxConsentParticipant().withdraw(user.user_id, unit, datetime.now(UTC)) == 2
        await unit.commit()
    async with flow.unit_of_work() as unit:
        assert await unit.tax.count_for_user(user.user_id) == (0, 0)
