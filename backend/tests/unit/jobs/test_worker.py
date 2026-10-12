from __future__ import annotations

import json

import pytest

from finbot.infrastructure.email.arq_outbox import SEND_EMAIL_JOB
from finbot.infrastructure.email.smtp_sender import SmtpEmailSender
from finbot.infrastructure.logging import configure_logging
from finbot.interfaces.email_outbox import OutboundEmail
from finbot.jobs.tasks.email import (
    EMAIL_SENDER_CONTEXT_KEY,
    MAX_ATTEMPTS,
    send_transactional_email,
)
from finbot.jobs.worker import build_email_sender, build_worker_settings, log_worker_heartbeat
from tests.conftest import make_test_settings

REDIS_URL = "redis://queue-host:6380/2"


class NullSender:
    async def send(self, message: OutboundEmail) -> None:
        return None


SENDER = NullSender()


def test_build_worker_settings_points_at_configured_redis() -> None:
    settings = build_worker_settings(REDIS_URL, email_sender=SENDER)

    redis = settings["redis_settings"]
    assert (redis.host, redis.port, redis.database) == ("queue-host", 6380, 2)


def test_build_worker_settings_schedules_heartbeat() -> None:
    settings = build_worker_settings(REDIS_URL, email_sender=SENDER)

    assert [job.coroutine for job in settings["cron_jobs"]] == [log_worker_heartbeat]


def test_email_job_is_registered_under_the_name_the_outbox_enqueues() -> None:
    settings = build_worker_settings(REDIS_URL, email_sender=SENDER)

    (function,) = settings["functions"]
    assert (function.name, function.coroutine) == (SEND_EMAIL_JOB, send_transactional_email)
    assert function.max_tries == MAX_ATTEMPTS


def test_email_sender_is_shared_with_every_job_through_the_context() -> None:
    settings = build_worker_settings(REDIS_URL, email_sender=SENDER)

    assert settings["ctx"] == {EMAIL_SENDER_CONTEXT_KEY: SENDER}


def test_build_email_sender_uses_the_configured_smtp_server() -> None:
    sender = build_email_sender(make_test_settings(smtp_host="mail-host", smtp_port=2525))

    assert isinstance(sender, SmtpEmailSender)


async def test_log_worker_heartbeat_emits_event(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="INFO", renders_json=True)

    await log_worker_heartbeat({"job_try": 1})

    events = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.strip()]
    assert events[-1]["event"] == "worker_heartbeat"
