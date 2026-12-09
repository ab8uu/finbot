from __future__ import annotations

import time
from typing import Protocol
from uuid import UUID

from arq import Retry

from finbot.infrastructure.logging import get_logger
from finbot.infrastructure.metrics import JOB_SECONDS, JOBS
from finbot.orchestration.job_records import RunOutcome, RunResult

_logger = get_logger(__name__)


class RunnerLike(Protocol):
    async def run(self, job_id: UUID) -> RunResult: ...


async def run_once(runner: RunnerLike, job_id: str, event: str) -> str:
    started = time.perf_counter()
    try:
        result = await runner.run(UUID(job_id))
    except Exception:
        JOBS.labels(event, "crashed").inc()
        raise
    finally:
        JOB_SECONDS.labels(event).observe(time.perf_counter() - started)
    JOBS.labels(event, result.outcome.value).inc()
    _logger.info(event, job_id=job_id, outcome=result.outcome.value)
    if result.outcome is RunOutcome.RETRY:
        raise Retry(defer=result.retry_in_seconds)
    return result.outcome.value
