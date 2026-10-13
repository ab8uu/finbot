"""Background job: ingest one uploaded document (UC-04 steps 4-10).

The runner does the work and keeps the ``jobs`` table true; this task only
translates its verdict into queue mechanics - a deferred retry, or done.
A minute-by-minute sweep re-queues jobs whose enqueue was lost or whose
worker died, so the database, not Redis, is what guarantees progress.
"""

from __future__ import annotations

from typing import Any, Protocol
from uuid import UUID

from arq import Retry

from finbot.infrastructure.logging import get_logger
from finbot.infrastructure.queue.arq_job_queue import DOCUMENT_INGESTION_TASK
from finbot.orchestration.ingestion_runner import RunOutcome, RunResult

INGESTION_RUNNER_CONTEXT_KEY = "ingestion_runner"
REDIS_CONTEXT_KEY = "redis"

_logger = get_logger(__name__)


class IngestionRunnerLike(Protocol):
    """What the task needs from the runner; tests pass a fake."""

    async def run(self, job_id: UUID) -> RunResult:
        """Run one attempt."""
        ...

    async def stalled_job_ids(self) -> list[UUID]:
        """Jobs to hand to the queue again."""
        ...


async def run_document_ingestion(ctx: dict[Any, Any], job_id: str) -> str:
    """ARQ entry point; returns the outcome for the job's result record."""
    runner: IngestionRunnerLike = ctx[INGESTION_RUNNER_CONTEXT_KEY]
    result = await runner.run(UUID(job_id))
    _logger.info("document_ingestion_ran", job_id=job_id, outcome=result.outcome.value)
    if result.outcome is RunOutcome.RETRY:
        raise Retry(defer=result.retry_in_seconds)
    return result.outcome.value


async def requeue_stalled_jobs(ctx: dict[Any, Any]) -> int:
    """Cron: hand stalled jobs back to the queue. ARQ ignores ids it already holds."""
    runner: IngestionRunnerLike = ctx[INGESTION_RUNNER_CONTEXT_KEY]
    stalled = await runner.stalled_job_ids()
    for job_id in stalled:
        await ctx[REDIS_CONTEXT_KEY].enqueue_job(
            DOCUMENT_INGESTION_TASK, str(job_id), _job_id=str(job_id)
        )
    if stalled:
        _logger.info("stalled_jobs_requeued", count=len(stalled))
    return len(stalled)
