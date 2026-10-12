from __future__ import annotations

import json

import pytest

from finbot.infrastructure.logging import configure_logging
from finbot.jobs.worker import build_worker_settings, log_worker_heartbeat

REDIS_URL = "redis://queue-host:6380/2"


def test_build_worker_settings_points_at_configured_redis() -> None:
    settings = build_worker_settings(REDIS_URL)

    redis = settings["redis_settings"]
    assert (redis.host, redis.port, redis.database) == ("queue-host", 6380, 2)


def test_build_worker_settings_schedules_heartbeat() -> None:
    settings = build_worker_settings(REDIS_URL)

    assert [job.coroutine for job in settings["cron_jobs"]] == [log_worker_heartbeat]


async def test_log_worker_heartbeat_emits_event(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="INFO", renders_json=True)

    await log_worker_heartbeat({"job_try": 1})

    events = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.strip()]
    assert events[-1]["event"] == "worker_heartbeat"
