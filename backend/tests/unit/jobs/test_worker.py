from __future__ import annotations

import json
from typing import Any

import pytest

from finbot.infrastructure.email.arq_outbox import SEND_EMAIL_JOB
from finbot.infrastructure.email.smtp_sender import SmtpEmailSender
from finbot.infrastructure.logging import configure_logging
from finbot.infrastructure.queue.arq_job_queue import (
    DOCUMENT_INGESTION_TASK,
    RECONCILIATION_TASK,
    TRANSACTION_IMPORT_TASK,
)
from finbot.interfaces.email_outbox import OutboundEmail
from finbot.jobs.tasks.document_ingestion import (
    INGESTION_RUNNER_CONTEXT_KEY,
    run_document_ingestion,
)
from finbot.jobs.tasks.email import (
    EMAIL_SENDER_CONTEXT_KEY,
    MAX_ATTEMPTS,
    send_transactional_email,
)
from finbot.jobs.tasks.maintenance import SWEEPER_CONTEXT_KEY, sweep_background_work
from finbot.jobs.tasks.reconciliation import (
    IMPORT_RUNNER_CONTEXT_KEY,
    RECONCILIATION_RUNNER_CONTEXT_KEY,
    run_reconciliation,
    run_transaction_import,
)
from finbot.jobs.worker import (
    INGESTION_MAX_TRIES,
    JOB_MAX_TRIES,
    build_email_sender,
    build_runners,
    build_worker_settings,
    log_worker_heartbeat,
)
from finbot.orchestration.import_runner import ImportRunner
from finbot.orchestration.ingestion_runner import IngestionRunner
from finbot.orchestration.reconciliation_runner import ReconciliationRunner
from tests.conftest import make_test_settings
from tests.fakes.worker_fakes import idle_runners

REDIS_URL = "redis://queue-host:6380/2"


class NullSender:
    async def send(self, message: OutboundEmail) -> None:
        return None


SENDER = NullSender()
RUNNERS = idle_runners()


def _settings(**kwargs: Any) -> dict[str, Any]:  # noqa: ANN401 - forwarded keyword arguments
    return build_worker_settings(REDIS_URL, email_sender=SENDER, runners=RUNNERS, **kwargs)


def test_build_worker_settings_points_at_configured_redis() -> None:
    redis = _settings()["redis_settings"]

    assert (redis.host, redis.port, redis.database) == ("queue-host", 6380, 2)


def test_build_worker_settings_schedules_heartbeat_and_requeue_sweep() -> None:
    crons = [job.coroutine for job in _settings()["cron_jobs"]]

    assert crons == [log_worker_heartbeat, sweep_background_work]


def test_jobs_are_registered_under_the_names_their_producers_enqueue() -> None:
    functions = {function.name: function for function in _settings()["functions"]}

    assert functions[SEND_EMAIL_JOB].coroutine is send_transactional_email
    assert functions[SEND_EMAIL_JOB].max_tries == MAX_ATTEMPTS
    assert functions[DOCUMENT_INGESTION_TASK].coroutine is run_document_ingestion
    assert functions[TRANSACTION_IMPORT_TASK].coroutine is run_transaction_import
    assert functions[RECONCILIATION_TASK].coroutine is run_reconciliation


def test_arq_never_gives_up_before_the_runner_does() -> None:
    functions = {function.name: function for function in _settings()["functions"]}

    assert functions[DOCUMENT_INGESTION_TASK].max_tries == INGESTION_MAX_TRIES
    assert functions[RECONCILIATION_TASK].max_tries == JOB_MAX_TRIES
    assert min(INGESTION_MAX_TRIES, JOB_MAX_TRIES) > 3


def test_collaborators_are_shared_with_every_job_through_the_context() -> None:
    assert _settings()["ctx"] == {
        EMAIL_SENDER_CONTEXT_KEY: SENDER,
        INGESTION_RUNNER_CONTEXT_KEY: RUNNERS.ingestion,
        IMPORT_RUNNER_CONTEXT_KEY: RUNNERS.imports,
        RECONCILIATION_RUNNER_CONTEXT_KEY: RUNNERS.reconciliation,
        SWEEPER_CONTEXT_KEY: RUNNERS.sweeper,
    }


async def test_shutdown_releases_the_workers_resources() -> None:
    closed: list[str] = []

    async def close() -> None:
        closed.append("engine")

    await _settings(closers=(close,))["on_shutdown"]({})

    assert closed == ["engine"]


def test_build_email_sender_uses_the_configured_smtp_server() -> None:
    sender = build_email_sender(make_test_settings(smtp_host="mail-host", smtp_port=2525))

    assert isinstance(sender, SmtpEmailSender)


async def test_build_runners_wires_every_job_without_loading_models() -> None:
    runners, closers = build_runners(make_test_settings())

    assert (
        isinstance(runners.ingestion, IngestionRunner),
        isinstance(runners.imports, ImportRunner),
        isinstance(runners.reconciliation, ReconciliationRunner),
    ) == (True, True, True)
    for close in closers:
        await close()


async def test_log_worker_heartbeat_emits_event(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="INFO", renders_json=True)

    await log_worker_heartbeat({"job_try": 1})

    events = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.strip()]
    assert events[-1]["event"] == "worker_heartbeat"
