"""The sweep requeues stalled jobs under their own task and expires stale uploads."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from finbot.domain.enums import JobStatus, JobType
from finbot.domain.models.job import Job
from finbot.infrastructure.queue.arq_job_queue import (
    DOCUMENT_INGESTION_TASK,
    RECONCILIATION_TASK,
    TAX_CALCULATION_TASK,
    TAX_QUESTION_TASK,
    TRANSACTION_IMPORT_TASK,
)
from finbot.jobs.tasks.maintenance import (
    REDIS_CONTEXT_KEY,
    SWEEPER_CONTEXT_KEY,
    sweep_background_work,
)
from finbot.jobs.tasks.reconciliation import IMPORT_RUNNER_CONTEXT_KEY

NOW = datetime(2026, 10, 14, 9, 0, tzinfo=UTC)


class ListedSweeper:
    def __init__(self, jobs: list[Job]) -> None:
        self.jobs = jobs

    async def stalled_jobs(self) -> list[Job]:
        return self.jobs


class CountingImports:
    def __init__(self) -> None:
        self.sweeps = 0

    async def expire_unmapped(self) -> int:
        self.sweeps += 1
        return 2


class RecordingRedis:
    def __init__(self) -> None:
        self.enqueued: list[tuple[str, tuple[object, ...], str]] = []

    async def enqueue_job(self, function: str, *args: object, _job_id: str) -> None:
        self.enqueued.append((function, args, _job_id))


def _job(job_type: JobType) -> Job:
    return Job(uuid4(), job_type, uuid4(), uuid4(), JobStatus.QUEUED, NOW)


async def test_each_stalled_job_is_requeued_under_its_own_task_and_id() -> None:
    jobs = [
        _job(JobType.DOCUMENT_INGESTION),
        _job(JobType.TRANSACTION_IMPORT),
        _job(JobType.RECONCILIATION),
        _job(JobType.TAX_QUERY),
        _job(JobType.TAX_CALCULATION),
    ]
    redis = RecordingRedis()
    ctx = {
        SWEEPER_CONTEXT_KEY: ListedSweeper(jobs),
        IMPORT_RUNNER_CONTEXT_KEY: CountingImports(),
        REDIS_CONTEXT_KEY: redis,
    }

    count = await sweep_background_work(ctx)

    assert count == len(jobs)
    assert redis.enqueued == [
        (task, (str(job.job_id),), str(job.job_id))
        for task, job in zip(
            (
                DOCUMENT_INGESTION_TASK,
                TRANSACTION_IMPORT_TASK,
                RECONCILIATION_TASK,
                TAX_QUESTION_TASK,
                TAX_CALCULATION_TASK,
            ),
            jobs,
            strict=True,
        )
    ]


async def test_the_sweep_expires_unmapped_uploads() -> None:
    imports = CountingImports()
    ctx = {
        SWEEPER_CONTEXT_KEY: ListedSweeper([]),
        IMPORT_RUNNER_CONTEXT_KEY: imports,
        REDIS_CONTEXT_KEY: RecordingRedis(),
    }

    await sweep_background_work(ctx)

    assert imports.sweeps == 1
