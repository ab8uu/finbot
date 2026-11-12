"""The one thing every runner-backed task does: run once, then defer or finish.

Ingestion, import and reconciliation runners each keep the ``jobs`` table
true themselves and answer with a verdict; turning a RETRY verdict into an
ARQ deferral is the same for all of them, so it lives here once.
"""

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
    """What a task needs from its runner; tests pass a fake."""

    async def run(self, job_id: UUID) -> RunResult:
        """Run one attempt."""
        ...


async def run_once(runner: RunnerLike, job_id: str, event: str) -> str:
    """Run one attempt and log the outcome; a RETRY verdict defers the job."""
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
