"""Cron: the minute-by-minute sweep that keeps background work moving.

Stalled jobs of every kind - an enqueue that never reached Redis, a worker
that died mid-run - are handed back to the queue under the task their type
names; ARQ ignores ids it already holds, so a healthy job is never doubled.
Uploads nobody mapped within a day are expired in the same sweep.
"""

from __future__ import annotations

from typing import Any, Protocol

from finbot.domain.enums import JobType
from finbot.domain.models.job import Job
from finbot.infrastructure.logging import get_logger
from finbot.infrastructure.queue.arq_job_queue import (
    DOCUMENT_INGESTION_TASK,
    RECONCILIATION_TASK,
    TAX_CALCULATION_TASK,
    TAX_QUESTION_TASK,
    TRANSACTION_IMPORT_TASK,
)
from finbot.jobs.tasks.reconciliation import IMPORT_RUNNER_CONTEXT_KEY

SWEEPER_CONTEXT_KEY = "job_sweeper"
REDIS_CONTEXT_KEY = "redis"
TASK_FOR_JOB_TYPE = {
    JobType.DOCUMENT_INGESTION: DOCUMENT_INGESTION_TASK,
    JobType.TRANSACTION_IMPORT: TRANSACTION_IMPORT_TASK,
    JobType.RECONCILIATION: RECONCILIATION_TASK,
    JobType.TAX_QUERY: TAX_QUESTION_TASK,
    JobType.TAX_CALCULATION: TAX_CALCULATION_TASK,
}

_logger = get_logger(__name__)


class SweeperLike(Protocol):
    """What the sweep needs to find stalled work."""

    async def stalled_jobs(self) -> list[Job]:
        """Jobs to hand to the queue again."""
        ...


class ExpiringImports(Protocol):
    """What the sweep needs to expire unmapped uploads."""

    async def expire_unmapped(self) -> int:
        """Expire stale uploads; return how many."""
        ...


async def sweep_background_work(ctx: dict[Any, Any]) -> int:
    """Requeue stalled jobs by type and expire stale uploads; returns jobs requeued."""
    sweeper: SweeperLike = ctx[SWEEPER_CONTEXT_KEY]
    stalled = await sweeper.stalled_jobs()
    for job in stalled:
        await ctx[REDIS_CONTEXT_KEY].enqueue_job(
            TASK_FOR_JOB_TYPE[job.job_type], str(job.job_id), _job_id=str(job.job_id)
        )
    if stalled:
        _logger.info("stalled_jobs_requeued", count=len(stalled))
    imports: ExpiringImports = ctx[IMPORT_RUNNER_CONTEXT_KEY]
    expired = await imports.expire_unmapped()
    if expired:
        _logger.info("unmapped_imports_expired", count=expired)
    return len(stalled)
