"""M5 on top of the shared harness: the question and calculation flows over in-memory stores.

The real corpus is loaded into the in-memory vector index and graph, the
knowledge base is active, and the language model is a ``ScriptedLlm`` that
records every prompt - so a test sees exactly what reached the model and
what reached the embedding service.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import UUID

from finbot.application.tax_calculation_service import SalaryTaxRequest, TaxCalculationService
from finbot.application.tax_question_service import TaxQuestionService
from finbot.domain.enums import KnowledgeBaseStatus
from finbot.domain.models.knowledge_base import KnowledgeBaseVersion
from finbot.domain.models.tax import TaxCalculation, TaxQuery
from finbot.domain.models.user import User
from finbot.interfaces.pii_masker import IPiiMasker
from finbot.orchestration.evidence_retrieval import EvidenceRetrieval
from finbot.orchestration.job_records import RunResult
from finbot.orchestration.nodes.reasoning.dependencies import ReasoningDependencies
from finbot.orchestration.reasoning_graph import build_calculation_graph, build_question_graph
from finbot.orchestration.reasoning_runner import CalculationRunner, QuestionRunner
from finbot.services.reasoning.explanation_drafter import ExplanationDrafter
from finbot.services.reasoning.general_replier import GeneralReplier
from finbot.services.reasoning.question_translator import QuestionTranslator
from finbot.services.reasoning.rule_registry import RuleRegistry
from finbot.services.verification.verification_service import VerificationService
from tests.fakes.harness import Harness
from tests.fakes.in_memory_unit_of_work import InMemoryUnitOfWork
from tests.fakes.ingestion import PatternMasker
from tests.fakes.llm import ScriptedLlm
from tests.unit.services.retrieval.knowledge_base import CORPUS, Stores

EMBEDDING_MODEL = "scripted@1"


class ReasoningHarness:
    """The M5 services and runners, sharing the harness's store, clock, cipher and queue."""

    def __init__(
        self,
        harness: Harness,
        stores: Stores,
        *,
        masker: IPiiMasker | None = None,
        rules: RuleRegistry | None = None,
        publish: bool = True,
    ) -> None:
        self.harness = harness
        self.stores = stores
        self.llm = ScriptedLlm()
        self.rules = rules or RuleRegistry()
        if publish:
            self.publish_knowledge_base(CORPUS.coverage_end)

        def unit_of_work() -> InMemoryUnitOfWork:
            return InMemoryUnitOfWork(harness.store)

        self.dependencies = ReasoningDependencies(
            unit_of_work=unit_of_work,
            cipher=harness.cipher,
            masker=masker or PatternMasker(),
            retrieval=EvidenceRetrieval(
                unit_of_work, stores.retriever, harness.clock, embedding_model=EMBEDDING_MODEL
            ),
            translator=QuestionTranslator(self.llm),
            drafter=ExplanationDrafter(self.llm),
            general=GeneralReplier(self.llm),
            verifier=VerificationService(self.llm),
            rules=self.rules,
            clock=harness.clock,
        )
        self.questions = TaxQuestionService(
            unit_of_work=unit_of_work,
            cipher=harness.cipher,
            job_queue=harness.job_queue,
            clock=harness.clock,
        )
        self.calculations = TaxCalculationService(
            unit_of_work=unit_of_work,
            job_queue=harness.job_queue,
            clock=harness.clock,
            rules=self.rules,
        )
        self.question_runner = QuestionRunner(
            self.dependencies, build_question_graph(self.dependencies)
        )
        self.calculation_runner = CalculationRunner(
            self.dependencies, build_calculation_graph(self.dependencies)
        )

    def publish_knowledge_base(self, coverage_end: date) -> None:
        version = KnowledgeBaseVersion(
            version_id=self.stores.knowledge_base,
            label=CORPUS.label,
            status=KnowledgeBaseStatus.DRAFT,
            coverage_start=CORPUS.coverage_start,
            coverage_end=coverage_end,
            corpus_digest=CORPUS.digest,
            embedding_model=EMBEDDING_MODEL,
            provision_count=len(CORPUS.versions),
            created_at=self.harness.clock.now(),
        ).activated(self.harness.clock.now())
        self.harness.store.state.knowledge_base.versions[version.version_id] = version

    async def ask(
        self,
        user: User,
        question: str,
        *,
        tax_year: int | None = None,
        conversation_id: UUID | None = None,
    ) -> TaxQuery:
        """Ask, run the worker's job once, and return the question as stored."""
        asked = await self.questions.ask(
            user.user_id, question, tax_year=tax_year, conversation_id=conversation_id
        )
        await self.run_question()
        return self.query(asked.query_id)

    async def run_question(self) -> RunResult:
        return await self.question_runner.run(self.harness.job_queue.questions[-1])

    async def calculate(
        self,
        user: User,
        tax_year: int,
        taxable_income: str,
        *,
        salaried: bool = True,
        deducted: str | None = None,
    ) -> TaxCalculation:
        """Request, run the worker's job once, and return the calculation as stored."""
        requested = await self.calculations.request(
            user.user_id,
            SalaryTaxRequest(
                tax_year=tax_year,
                taxable_income=Decimal(taxable_income),
                salary_exceeds_75_percent=salaried,
                tax_already_deducted=None if deducted is None else Decimal(deducted),
            ),
        )
        await self.calculation_runner.run(self.harness.job_queue.calculations[-1])
        return self.calculation(requested.calculation_id)

    def query(self, query_id: UUID) -> TaxQuery:
        return self.harness.store.state.tax.queries[query_id]

    def calculation(self, calculation_id: UUID) -> TaxCalculation:
        return self.harness.store.state.tax.calculations[calculation_id]

    def evidence_versions(self, evidence_ids: tuple[UUID, ...]) -> list[str]:
        """The provision versions the stored evidence ids stand for, in order."""
        records = self.harness.store.state.knowledge_base.evidence
        return [records[i].provision_version_id for i in evidence_ids]
