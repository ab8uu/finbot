"""ARQ worker entrypoint: ``python -m finbot.jobs.worker``.

The worker runs transactional email (M1), document ingestion (M2), and
transaction imports and reconciliation runs (M3). Those three are recorded
in the Postgres ``jobs`` table, and a sweep each minute re-queues any job
whose enqueue was lost or whose worker died, and expires stale uploads.
Email is fire-and-forget with retries, so it has no row there. A heartbeat
cron gives operators a liveness signal in the logs.

The OCR, PII and embedding models live here, not in the API: each loads on
first use and stays resident for the life of the process. The PII masker is
shared by ingestion and by reconciliation's semantic matching.

Configuration is read in ``main()``, not at import time, so importing this
module (as the tests do) never requires a configured environment.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol

from arq import cron
from arq.connections import RedisSettings
from arq.cron import CronJob
from arq.worker import Function, func, run_worker

from finbot.config import Settings, load_settings
from finbot.domain.models.job import MAX_INGESTION_ATTEMPTS, MAX_JOB_ATTEMPTS
from finbot.infrastructure.clock import SystemClock
from finbot.infrastructure.crypto.envelope_cipher import AesGcmEnvelopeCipher
from finbot.infrastructure.crypto.identifier_digest import HmacIdentifierProtector
from finbot.infrastructure.database.session import build_engine, build_session_factory
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork
from finbot.infrastructure.email.arq_outbox import SEND_EMAIL_JOB
from finbot.infrastructure.email.smtp_sender import SmtpEmailSender, SmtpSettings
from finbot.infrastructure.embedding.local_embedding_service import LocalEmbeddingService
from finbot.infrastructure.logging import configure_logging, get_logger
from finbot.infrastructure.queue.arq_job_queue import (
    DOCUMENT_INGESTION_TASK,
    RECONCILIATION_TASK,
    TRANSACTION_IMPORT_TASK,
)
from finbot.infrastructure.storage.filesystem_blob_store import FilesystemBlobStore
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
from finbot.orchestration.import_runner import ImportDependencies, ImportRunner
from finbot.orchestration.ingestion_graph import build_ingestion_graph
from finbot.orchestration.ingestion_runner import IngestionRunner
from finbot.orchestration.job_records import JobSweeper
from finbot.orchestration.nodes.ingestion.dependencies import IngestionDependencies
from finbot.orchestration.nodes.reconciliation.dependencies import ReconciliationDependencies
from finbot.orchestration.reconciliation_graph import build_reconciliation_graph
from finbot.orchestration.reconciliation_runner import ReconciliationRunner
from finbot.services.document_intelligence.field_protection import FieldProtector
from finbot.services.document_intelligence.ocr_engine import PaddleOcrEngine
from finbot.services.document_intelligence.pii_masker import GlinerPiiMasker

HEARTBEAT_SECOND = 0  # once a minute, on the minute
REQUEUE_SECOND = 30  # once a minute, between heartbeats
# OCR is CPU-bound and serialised per process; more parallel jobs only queue up inside.
MAX_CONCURRENT_JOBS = 4
INGESTION_TIMEOUT_SECONDS = 600
# A run over 50,000 records must finish well inside this.
RECONCILIATION_TIMEOUT_SECONDS = 900
# ARQ must never give up before the runner's own attempt limit does.
INGESTION_MAX_TRIES = MAX_INGESTION_ATTEMPTS + 2
JOB_MAX_TRIES = MAX_JOB_ATTEMPTS + 2

Closer = Callable[[], Awaitable[Any]]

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
    ]
    cron_jobs: list[CronJob] = [
        cron(log_worker_heartbeat, second=HEARTBEAT_SECOND),
        cron(sweep_background_work, second=REQUEUE_SECOND, run_at_startup=True),
    ]

    async def shut_down(_ctx: dict[Any, Any]) -> None:
        for close in closers:
            await close()

    return {
        "functions": functions,
        "cron_jobs": cron_jobs,
        "redis_settings": RedisSettings.from_dsn(redis_url),
        "max_jobs": MAX_CONCURRENT_JOBS,
        "on_shutdown": shut_down,
        "ctx": {
            EMAIL_SENDER_CONTEXT_KEY: email_sender,
            INGESTION_RUNNER_CONTEXT_KEY: runners.ingestion,
            IMPORT_RUNNER_CONTEXT_KEY: runners.imports,
            RECONCILIATION_RUNNER_CONTEXT_KEY: runners.reconciliation,
            SWEEPER_CONTEXT_KEY: runners.sweeper,
        },
    }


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


def build_runners(settings: Settings) -> tuple[WorkerRunners, list[Closer]]:
    """Every runner wired to PostgreSQL, the blob volume and the local models."""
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
    reconciliation = ReconciliationDependencies(
        unit_of_work=unit_of_work,
        cipher=cipher,
        masker=masker,
        embeddings=LocalEmbeddingService(),
        clock=clock,
    )
    runners = WorkerRunners(
        ingestion=IngestionRunner(ingestion, build_ingestion_graph(ingestion)),
        imports=ImportRunner(ImportDependencies(unit_of_work, blobs, cipher, clock)),
        reconciliation=ReconciliationRunner(
            reconciliation, build_reconciliation_graph(reconciliation)
        ),
        sweeper=JobSweeper(unit_of_work, clock),
    )
    return runners, [engine.dispose]


def main() -> None:
    """Read configuration, configure logging and run the worker until stopped."""
    settings = load_settings()
    configure_logging(level=settings.log_level.value, renders_json=settings.renders_json_logs)
    _logger.info("worker_starting")
    runners, closers = build_runners(settings)
    run_worker(
        build_worker_settings(
            settings.redis_url,
            email_sender=build_email_sender(settings),
            runners=runners,
            closers=tuple(closers),
        )
    )


if __name__ == "__main__":
    main()
