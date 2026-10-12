"""ARQ worker entrypoint: ``python -m finbot.jobs.worker``.

M0 registers no job types - extraction (M2) and reconciliation (M3) add theirs,
each recording its state in the Postgres ``jobs`` table. ARQ refuses to start
with nothing registered, so the worker runs one heartbeat cron: it gives
operators a liveness signal in the logs and proves the queue wiring in M0.

Configuration is read in ``main()``, not at import time, so importing this
module (as the tests do) never requires a configured environment.
"""

from __future__ import annotations

from typing import Any

from arq import cron
from arq.connections import RedisSettings
from arq.cron import CronJob
from arq.worker import run_worker

from finbot.config import load_settings
from finbot.infrastructure.logging import configure_logging, get_logger

HEARTBEAT_SECOND = 0  # once a minute, on the minute

_logger = get_logger(__name__)


async def log_worker_heartbeat(
    ctx: dict[Any, Any],
    *_args: Any,  # noqa: ANN401 - ARQ's WorkerCoroutine signature
    **_kwargs: Any,  # noqa: ANN401 - ARQ's WorkerCoroutine signature
) -> None:
    """Emit one structured heartbeat so a silent worker is noticed."""
    _logger.info("worker_heartbeat", job_try=ctx.get("job_try"))


def build_worker_settings(redis_url: str) -> dict[str, Any]:
    """Everything ARQ needs; job types are appended here as milestones add them."""
    cron_jobs: list[CronJob] = [cron(log_worker_heartbeat, second=HEARTBEAT_SECOND)]
    return {
        "functions": [],
        "cron_jobs": cron_jobs,
        "redis_settings": RedisSettings.from_dsn(redis_url),
    }


def main() -> None:
    """Read configuration, configure logging and run the worker until stopped."""
    settings = load_settings()
    configure_logging(level=settings.log_level.value, renders_json=settings.renders_json_logs)
    _logger.info("worker_starting")
    run_worker(build_worker_settings(settings.redis_url))


if __name__ == "__main__":
    main()
