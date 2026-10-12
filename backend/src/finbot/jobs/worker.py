"""ARQ worker entrypoint: ``python -m finbot.jobs.worker``.

M1 registers transactional email delivery. Extraction (M2) and reconciliation
(M3) add their job types later, each recording its state in the Postgres
``jobs`` table; email is fire-and-forget with retries, so it has no row there.
A heartbeat cron gives operators a liveness signal in the logs.

Configuration is read in ``main()``, not at import time, so importing this
module (as the tests do) never requires a configured environment.
"""

from __future__ import annotations

from typing import Any

from arq import cron
from arq.connections import RedisSettings
from arq.cron import CronJob
from arq.worker import Function, func, run_worker

from finbot.config import Settings, load_settings
from finbot.infrastructure.email.arq_outbox import SEND_EMAIL_JOB
from finbot.infrastructure.email.smtp_sender import SmtpEmailSender, SmtpSettings
from finbot.infrastructure.logging import configure_logging, get_logger
from finbot.jobs.tasks.email import (
    EMAIL_SENDER_CONTEXT_KEY,
    MAX_ATTEMPTS,
    EmailSender,
    send_transactional_email,
)

HEARTBEAT_SECOND = 0  # once a minute, on the minute

_logger = get_logger(__name__)


async def log_worker_heartbeat(
    ctx: dict[Any, Any],
    *_args: Any,  # noqa: ANN401 - ARQ's WorkerCoroutine signature
    **_kwargs: Any,  # noqa: ANN401 - ARQ's WorkerCoroutine signature
) -> None:
    """Emit one structured heartbeat so a silent worker is noticed."""
    _logger.info("worker_heartbeat", job_try=ctx.get("job_try"))


def build_worker_settings(redis_url: str, *, email_sender: EmailSender) -> dict[str, Any]:
    """Everything ARQ needs; job types are appended here as milestones add them."""
    functions: list[Function] = [
        # Registered under the name the outbox enqueues, so the two cannot drift.
        func(send_transactional_email, name=SEND_EMAIL_JOB, max_tries=MAX_ATTEMPTS),
    ]
    cron_jobs: list[CronJob] = [cron(log_worker_heartbeat, second=HEARTBEAT_SECOND)]
    return {
        "functions": functions,
        "cron_jobs": cron_jobs,
        "redis_settings": RedisSettings.from_dsn(redis_url),
        "ctx": {EMAIL_SENDER_CONTEXT_KEY: email_sender},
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


def main() -> None:
    """Read configuration, configure logging and run the worker until stopped."""
    settings = load_settings()
    configure_logging(level=settings.log_level.value, renders_json=settings.renders_json_logs)
    _logger.info("worker_starting")
    run_worker(build_worker_settings(settings.redis_url, email_sender=build_email_sender(settings)))


if __name__ == "__main__":
    main()
