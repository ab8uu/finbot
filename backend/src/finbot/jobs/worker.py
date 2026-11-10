"""ARQ worker entrypoint: ``python -m finbot.jobs.worker``.

The worker runs transactional email (M1), document ingestion (M2),
transaction imports and reconciliation runs (M3), and tax questions and
calculations (M5). All but email are recorded in the Postgres ``jobs``
table, and a sweep each minute re-queues any job whose enqueue was lost or
whose worker died, and expires stale uploads.
Email is fire-and-forget with retries, so it has no row there. A heartbeat
cron gives operators a liveness signal in the logs.

The OCR, PII and embedding models live here, not in the API: each loads on
first use and stays resident for the life of the process. The PII masker is
shared by ingestion, reconciliation's semantic matching and tax questions;
the embedding model by semantic matching and evidence retrieval. The
language model is reached only through ``ILlmService``. At startup every
tax rule version's worked cases are run and any blocked version is
reported (UC-11 E3.3).

Configuration is read in ``main()``, not at import time, so importing this
module (as the tests do) never requires a configured environment.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol

from arq import cron
from arq.connections import RedisSettings
from arq.cron import CronJob
from arq.worker import Function, func, run_worker

from finbot.config import LlmProvider, Settings, load_settings
from finbot.domain.models.job import MAX_INGESTION_ATTEMPTS, MAX_JOB_ATTEMPTS
from finbot.infrastructure.clock import SystemClock
from finbot.infrastructure.crypto.envelope_cipher import AesGcmEnvelopeCipher
from finbot.infrastructure.crypto.identifier_digest import HmacIdentifierProtector
from finbot.infrastructure.database.session import build_engine, build_session_factory
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork
from finbot.infrastructure.email.arq_outbox import SEND_EMAIL_JOB, ArqEmailOutbox
from finbot.infrastructure.email.smtp_sender import SmtpEmailSender, SmtpSettings
from finbot.infrastructure.embedding.local_embedding_service import LocalEmbeddingService
from finbot.infrastructure.graph.neo4j_knowledge_graph import Neo4jKnowledgeGraph
from finbot.infrastructure.llm.budgeted_llm_service import SONNET_5_5, BudgetedLlmService
from finbot.infrastructure.llm.gemini_llm_service import GeminiLlmService
from finbot.infrastructure.llm.openai_compatible_llm_service import (
    EndpointOptions,
    JsonMode,
    OpenAiCompatibleLlmService,
)
from finbot.infrastructure.llm.recorded_llm_service import RecordedLlmService, RecordingMode
from finbot.infrastructure.llm.unconfigured_llm_service import UnconfiguredLlmService
from finbot.infrastructure.llm.vllm_llm_service import VllmLlmService
from finbot.infrastructure.logging import configure_logging, get_logger
from finbot.infrastructure.queue.arq_job_queue import (
    DOCUMENT_INGESTION_TASK,
    RECONCILIATION_TASK,
    TAX_CALCULATION_TASK,
    TAX_QUESTION_TASK,
    TRANSACTION_IMPORT_TASK,
)
from finbot.infrastructure.storage.filesystem_blob_store import FilesystemBlobStore
from finbot.infrastructure.vector.qdrant_vector_index import QdrantVectorIndex
from finbot.interfaces.llm_service import ILlmService
from finbot.jobs.tasks.document_ingestion import (
    INGESTION_RUNNER_CONTEXT_KEY,
    run_document_ingestion,
)
from finbot.jobs.tasks.email import (
    EMAIL_SENDER_CONTEXT_KEY,
    MAX_ATTEMPTS,
    EmailSender,
    send_transactional_email,
)
from finbot.jobs.tasks.maintenance import SWEEPER_CONTEXT_KEY, SweeperLike, sweep_background_work
from finbot.jobs.tasks.reconciliation import (
    IMPORT_RUNNER_CONTEXT_KEY,
    RECONCILIATION_RUNNER_CONTEXT_KEY,
    run_reconciliation,
    run_transaction_import,
)
from finbot.jobs.tasks.runner_task import RunnerLike
from finbot.jobs.tasks.tax import (
    CALCULATION_RUNNER_CONTEXT_KEY,
    QUESTION_RUNNER_CONTEXT_KEY,
    run_tax_calculation,
    run_tax_question,
)
from finbot.orchestration.evidence_retrieval import EvidenceRetrieval
from finbot.orchestration.import_runner import ImportDependencies, ImportRunner
from finbot.orchestration.ingestion_graph import build_ingestion_graph
from finbot.orchestration.ingestion_runner import IngestionRunner
from finbot.orchestration.job_records import JobSweeper
from finbot.orchestration.nodes.ingestion.dependencies import IngestionDependencies
from finbot.orchestration.nodes.reasoning.dependencies import ReasoningDependencies
from finbot.orchestration.nodes.reconciliation.dependencies import ReconciliationDependencies
from finbot.orchestration.reasoning_graph import build_calculation_graph, build_question_graph
from finbot.orchestration.reasoning_runner import CalculationRunner, QuestionRunner
from finbot.orchestration.reconciliation_graph import build_reconciliation_graph
from finbot.orchestration.reconciliation_runner import ReconciliationRunner
from finbot.orchestration.rule_self_check import report_blocked_rules
from finbot.services.document_intelligence.field_protection import FieldProtector
from finbot.services.document_intelligence.ocr_engine import PaddleOcrEngine
from finbot.services.document_intelligence.pii_masker import GlinerPiiMasker
from finbot.services.reasoning.explanation_drafter import ExplanationDrafter
from finbot.services.reasoning.question_translator import QuestionTranslator
from finbot.services.reasoning.rule_registry import RuleRegistry
from finbot.services.retrieval.retriever import EvidenceRetriever
from finbot.services.verification.verification_service import VerificationService

HEARTBEAT_SECOND = 0  # once a minute, on the minute
REQUEUE_SECOND = 30  # once a minute, between heartbeats
# OCR is CPU-bound and serialised per process; more parallel jobs only queue up inside.
MAX_CONCURRENT_JOBS = 4
INGESTION_TIMEOUT_SECONDS = 600
# A run over 50,000 records must finish well inside this.
RECONCILIATION_TIMEOUT_SECONDS = 900
REDIS_CONNECT_TIMEOUT_SECONDS = 10
REDIS_CONNECT_RETRIES = 10
# Three model calls, each possibly waiting out a per-minute limit and retrying.
TAX_TIMEOUT_SECONDS = 300
# ARQ must never give up before the runner's own attempt limit does.
INGESTION_MAX_TRIES = MAX_INGESTION_ATTEMPTS + 2
JOB_MAX_TRIES = MAX_JOB_ATTEMPTS + 2

Closer = Callable[[], Awaitable[Any]]
Starter = Callable[[], Awaitable[Any]]

_logger = get_logger(__name__)


class ImportRunnerLike(RunnerLike, Protocol):
    """The import runner also expires stale uploads during the sweep."""

    async def expire_unmapped(self) -> int:
        """Expire uploads left unmapped; return how many."""
        ...


@dataclass(frozen=True, slots=True)
class WorkerRunners:
    """Everything the recorded jobs run on, built once per worker process."""

    ingestion: RunnerLike
    imports: ImportRunnerLike
    reconciliation: RunnerLike
    sweeper: SweeperLike
    questions: RunnerLike
    calculations: RunnerLike


async def log_worker_heartbeat(
    ctx: dict[Any, Any],
    *_args: Any,  # noqa: ANN401 - ARQ's WorkerCoroutine signature
    **_kwargs: Any,  # noqa: ANN401 - ARQ's WorkerCoroutine signature
) -> None:
    """Emit one structured heartbeat so a silent worker is noticed."""
    _logger.info("worker_heartbeat", job_try=ctx.get("job_try"))


def build_worker_settings(
    redis_url: str,
    *,
    email_sender: EmailSender,
    runners: WorkerRunners,
    closers: tuple[Closer, ...] = (),
    starters: tuple[Starter, ...] = (),
) -> dict[str, Any]:
    """Everything ARQ needs; job types are appended here as milestones add them."""
    functions: list[Function] = [
        # Registered under the names the producers enqueue, so they cannot drift.
        func(send_transactional_email, name=SEND_EMAIL_JOB, max_tries=MAX_ATTEMPTS),
        func(
            run_document_ingestion,
            name=DOCUMENT_INGESTION_TASK,
            max_tries=INGESTION_MAX_TRIES,
            timeout=INGESTION_TIMEOUT_SECONDS,
        ),
        func(
            run_transaction_import,
            name=TRANSACTION_IMPORT_TASK,
            max_tries=JOB_MAX_TRIES,
            timeout=INGESTION_TIMEOUT_SECONDS,
        ),
        func(
            run_reconciliation,
            name=RECONCILIATION_TASK,
            max_tries=JOB_MAX_TRIES,
            timeout=RECONCILIATION_TIMEOUT_SECONDS,
        ),
        func(
            run_tax_question,
            name=TAX_QUESTION_TASK,
            max_tries=JOB_MAX_TRIES,
            timeout=TAX_TIMEOUT_SECONDS,
        ),
        func(
            run_tax_calculation,
            name=TAX_CALCULATION_TASK,
            max_tries=JOB_MAX_TRIES,
            timeout=TAX_TIMEOUT_SECONDS,
        ),
    ]
    cron_jobs: list[CronJob] = [
        cron(log_worker_heartbeat, second=HEARTBEAT_SECOND),
        cron(sweep_background_work, second=REQUEUE_SECOND, run_at_startup=True),
    ]

    async def start_up(_ctx: dict[Any, Any]) -> None:
        for start in starters:
            await start()

    async def shut_down(_ctx: dict[Any, Any]) -> None:
        for close in closers:
            await close()

    return {
        "functions": functions,
        "cron_jobs": cron_jobs,
        "redis_settings": worker_redis_settings(redis_url),
        "max_jobs": MAX_CONCURRENT_JOBS,
        "on_startup": start_up,
        "on_shutdown": shut_down,
        "ctx": {
            EMAIL_SENDER_CONTEXT_KEY: email_sender,
            INGESTION_RUNNER_CONTEXT_KEY: runners.ingestion,
            IMPORT_RUNNER_CONTEXT_KEY: runners.imports,
            RECONCILIATION_RUNNER_CONTEXT_KEY: runners.reconciliation,
            SWEEPER_CONTEXT_KEY: runners.sweeper,
            QUESTION_RUNNER_CONTEXT_KEY: runners.questions,
            CALCULATION_RUNNER_CONTEXT_KEY: runners.calculations,
        },
    }


def worker_redis_settings(redis_url: str) -> RedisSettings:
    """ARQ's connection settings, patient enough for a worker busy with models.

    ARQ gives up connecting after one second by default, and a poll that cannot
    connect stops the worker. On a loaded CI runner, just after a document was
    ingested, one poll timed out that way and stopped the worker mid-suite.
    """
    redis = RedisSettings.from_dsn(redis_url)
    redis.conn_timeout = REDIS_CONNECT_TIMEOUT_SECONDS
    redis.conn_retries = REDIS_CONNECT_RETRIES
    return redis


def build_email_sender(settings: Settings) -> SmtpEmailSender:
    """SMTP sender from configuration; the only place the worker reads SMTP settings."""
    return SmtpEmailSender(
        SmtpSettings(
            host=settings.smtp_host,
            port=settings.smtp_port,
            from_address=settings.smtp_from_address,
            from_name=settings.smtp_from_name,
            use_starttls=settings.smtp_use_starttls,
            username=settings.smtp_username,
            password=settings.smtp_password,
        )
    )


def build_llm(settings: Settings) -> tuple[ILlmService, list[Closer]]:
    """The language model the settings name; with none configured, an unavailable one."""
    if settings.llm_provider is LlmProvider.RECORDED:
        recording = settings.llm_record
        delegate, closers = (
            _live_llm(settings, settings.llm_record_provider) if recording else (None, [])
        )
        return RecordedLlmService(
            settings.llm_recordings_path,
            mode=RecordingMode.RECORD if recording else RecordingMode.REPLAY,
            delegate=delegate,
        ), closers
    return _live_llm(settings, settings.llm_provider)


def _live_llm(settings: Settings, provider: LlmProvider) -> tuple[ILlmService, list[Closer]]:
    if provider is LlmProvider.VLLM:
        vllm = VllmLlmService(settings.vllm_base_url, settings.vllm_model)
        return vllm, [vllm.close]
    if provider is LlmProvider.ANTHROPIC:
        key = settings.anthropic_api_key
        if key is None or not key.get_secret_value():
            _logger.warning("llm_not_configured", provider=provider.value)
            return UnconfiguredLlmService("FINBOT_ANTHROPIC_API_KEY is not set"), []
        claude = OpenAiCompatibleLlmService(
            settings.anthropic_base_url,
            settings.anthropic_model,
            api_key=key.get_secret_value(),
            # Anthropic's endpoint takes only a strict json_schema, and Sonnet 5.5 no temperature.
            options=EndpointOptions(
                json_mode=JsonMode.SCHEMA, strict_schema=True, send_temperature=False
            ),
        )
        budgeted = BudgetedLlmService(
            claude,
            SONNET_5_5,
            Decimal(str(settings.llm_budget_usd)),
            settings.llm_spend_ledger,
            purpose=settings.llm_spend_purpose,
        )
        return budgeted, [claude.close]
    if settings.gemini_api_key is None or not settings.gemini_api_key.get_secret_value():
        _logger.warning("llm_not_configured", provider=provider.value)
        return UnconfiguredLlmService("FINBOT_GEMINI_API_KEY is not set"), []
    gemini = GeminiLlmService(
        settings.gemini_api_key.get_secret_value(),
        settings.gemini_models,
        requests_per_minute=settings.gemini_requests_per_minute,
        hedge_after_seconds=settings.gemini_hedge_after_seconds,
    )
    return gemini, []


def build_runners(
    settings: Settings,
) -> tuple[WorkerRunners, list[Closer], list[Starter]]:
    """Every runner wired to PostgreSQL, the blob volume, the stores and the models."""
    engine = build_engine(settings.database_url.get_secret_value())
    session_factory = build_session_factory(engine)

    def unit_of_work() -> SqlAlchemyUnitOfWork:
        return SqlAlchemyUnitOfWork(session_factory)

    clock = SystemClock()
    cipher = AesGcmEnvelopeCipher(settings.document_master_key_bytes)
    blobs = FilesystemBlobStore(settings.blob_storage_path)
    masker = GlinerPiiMasker(settings.gliner_model, revision=settings.gliner_revision or None)
    ingestion = IngestionDependencies(
        unit_of_work=unit_of_work,
        blob_store=blobs,
        cipher=cipher,
        ocr_engine=PaddleOcrEngine(),
        masker=masker,
        field_protector=FieldProtector(
            identifiers=HmacIdentifierProtector(
                settings.identifier_hmac_key.get_secret_value().encode()
            ),
            cipher=cipher,
        ),
        clock=clock,
        confidence_threshold=settings.extraction_confidence_threshold,
    )
    embeddings = LocalEmbeddingService()
    reconciliation = ReconciliationDependencies(
        unit_of_work=unit_of_work,
        cipher=cipher,
        masker=masker,
        embeddings=embeddings,
        clock=clock,
    )
    vectors = QdrantVectorIndex(settings.qdrant_url)
    graph = Neo4jKnowledgeGraph(
        settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password.get_secret_value()
    )
    llm, llm_closers = build_llm(settings)
    rules = RuleRegistry()
    reasoning = ReasoningDependencies(
        unit_of_work=unit_of_work,
        cipher=cipher,
        masker=masker,
        retrieval=EvidenceRetrieval(
            unit_of_work,
            EvidenceRetriever(embeddings, vectors, graph),
            clock,
            embedding_model=embeddings.model_id,
        ),
        translator=QuestionTranslator(llm),
        drafter=ExplanationDrafter(llm),
        verifier=VerificationService(llm),
        rules=rules,
        clock=clock,
    )
    outbox = ArqEmailOutbox(RedisSettings.from_dsn(settings.redis_url))

    async def check_rules() -> None:
        await report_blocked_rules(
            rules,
            unit_of_work=unit_of_work,
            outbox=outbox,
            clock=clock,
            admin_email=settings.admin_email,
        )

    runners = WorkerRunners(
        ingestion=IngestionRunner(ingestion, build_ingestion_graph(ingestion)),
        imports=ImportRunner(ImportDependencies(unit_of_work, blobs, cipher, clock)),
        reconciliation=ReconciliationRunner(
            reconciliation, build_reconciliation_graph(reconciliation)
        ),
        sweeper=JobSweeper(unit_of_work, clock),
        questions=QuestionRunner(reasoning, build_question_graph(reasoning)),
        calculations=CalculationRunner(reasoning, build_calculation_graph(reasoning)),
    )
    closers: list[Closer] = [
        *llm_closers,
        outbox.close,
        graph.close,
        vectors.close,
        engine.dispose,
    ]
    return runners, closers, [check_rules]


def main() -> None:
    """Read configuration, configure logging and run the worker until stopped."""
    settings = load_settings()
    configure_logging(level=settings.log_level.value, renders_json=settings.renders_json_logs)
    _logger.info("worker_starting")
    runners, closers, starters = build_runners(settings)
    run_worker(
        build_worker_settings(
            settings.redis_url,
            email_sender=build_email_sender(settings),
            runners=runners,
            closers=tuple(closers),
            starters=tuple(starters),
        )
    )


if __name__ == "__main__":
    main()
