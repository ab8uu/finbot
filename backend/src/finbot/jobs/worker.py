"""ARQ worker entrypoint: ``python -m finbot.jobs.worker``.

The worker runs transactional email (M1) and document ingestion (M2).
Ingestion is recorded in the Postgres ``jobs`` table, and a sweep each
minute re-queues any job whose enqueue was lost or whose worker died. Email
is fire-and-forget with retries, so it has no row there. A heartbeat cron
gives operators a liveness signal in the logs.

The OCR and PII models live here, not in the API: they load on the first
document and stay resident for the life of the process.

Configuration is read in ``main()``, not at import time, so importing this
module (as the tests do) never requires a configured environment.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from arq import cron
from arq.connections import RedisSettings
from arq.cron import CronJob
from arq.worker import Function, func, run_worker

from finbot.config import Settings, load_settings
from finbot.domain.models.job import MAX_INGESTION_ATTEMPTS
from finbot.infrastructure.clock import SystemClock
from finbot.infrastructure.crypto.envelope_cipher import AesGcmEnvelopeCipher
from finbot.infrastructure.crypto.identifier_digest import HmacIdentifierProtector
from finbot.infrastructure.database.session import build_engine, build_session_factory
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork
from finbot.infrastructure.email.arq_outbox import SEND_EMAIL_JOB
from finbot.infrastructure.email.smtp_sender import SmtpEmailSender, SmtpSettings
from finbot.infrastructure.logging import configure_logging, get_logger
from finbot.infrastructure.queue.arq_job_queue import DOCUMENT_INGESTION_TASK
from finbot.infrastructure.storage.filesystem_blob_store import FilesystemBlobStore
from finbot.jobs.tasks.document_ingestion import (
    INGESTION_RUNNER_CONTEXT_KEY,
    IngestionRunnerLike,
    requeue_stalled_jobs,
    run_document_ingestion,
)
from finbot.jobs.tasks.email import (
    EMAIL_SENDER_CONTEXT_KEY,
    MAX_ATTEMPTS,
    EmailSender,
    send_transactional_email,
)
from finbot.orchestration.ingestion_graph import build_ingestion_graph
from finbot.orchestration.ingestion_runner import IngestionRunner
from finbot.orchestration.nodes.ingestion.dependencies import IngestionDependencies
from finbot.services.document_intelligence.field_protection import FieldProtector
from finbot.services.document_intelligence.ocr_engine import PaddleOcrEngine
from finbot.services.document_intelligence.pii_masker import GlinerPiiMasker

HEARTBEAT_SECOND = 0  # once a minute, on the minute
REQUEUE_SECOND = 30  # once a minute, between heartbeats
# OCR is CPU-bound and serialised per process; more parallel jobs only queue up inside.
MAX_CONCURRENT_JOBS = 4
INGESTION_TIMEOUT_SECONDS = 600
# ARQ must never give up before the runner's own attempt limit does.
INGESTION_MAX_TRIES = MAX_INGESTION_ATTEMPTS + 2

Closer = Callable[[], Awaitable[Any]]

_logger = get_logger(__name__)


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
    ingestion_runner: IngestionRunnerLike,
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
    ]
    cron_jobs: list[CronJob] = [
        cron(log_worker_heartbeat, second=HEARTBEAT_SECOND),
        cron(requeue_stalled_jobs, second=REQUEUE_SECOND, run_at_startup=True),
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
            INGESTION_RUNNER_CONTEXT_KEY: ingestion_runner,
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


def build_ingestion_runner(settings: Settings) -> tuple[IngestionRunner, list[Closer]]:
    """The ingestion graph wired to PostgreSQL, the blob volume and the local models."""
    engine = build_engine(settings.database_url.get_secret_value())
    session_factory = build_session_factory(engine)
    cipher = AesGcmEnvelopeCipher(settings.document_master_key_bytes)
    dependencies = IngestionDependencies(
        unit_of_work=lambda: SqlAlchemyUnitOfWork(session_factory),
        blob_store=FilesystemBlobStore(settings.blob_storage_path),
        cipher=cipher,
        ocr_engine=PaddleOcrEngine(),
        masker=GlinerPiiMasker(settings.gliner_model),
        field_protector=FieldProtector(
            identifiers=HmacIdentifierProtector(
                settings.identifier_hmac_key.get_secret_value().encode()
            ),
            cipher=cipher,
        ),
        clock=SystemClock(),
        confidence_threshold=settings.extraction_confidence_threshold,
    )
    return IngestionRunner(dependencies, build_ingestion_graph(dependencies)), [engine.dispose]


def main() -> None:
    """Read configuration, configure logging and run the worker until stopped."""
    settings = load_settings()
    configure_logging(level=settings.log_level.value, renders_json=settings.renders_json_logs)
    _logger.info("worker_starting")
    runner, closers = build_ingestion_runner(settings)
    run_worker(
        build_worker_settings(
            settings.redis_url,
            email_sender=build_email_sender(settings),
            ingestion_runner=runner,
            closers=tuple(closers),
        )
    )


if __name__ == "__main__":
    main()
