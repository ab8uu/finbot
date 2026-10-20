"""Stand-in runners for worker tests that must not run any recorded job."""

from __future__ import annotations

from uuid import UUID

from finbot.domain.models.job import Job
from finbot.jobs.worker import WorkerRunners
from finbot.orchestration.job_records import RunResult


class IdleRunner:
    """Fails the test if the worker ever hands it a job."""

    async def run(self, job_id: UUID) -> RunResult:
        raise AssertionError("no recorded job is expected in this test")

    async def expire_unmapped(self) -> int:
        return 0


class IdleSweeper:
    """Nothing is ever stalled."""

    async def stalled_jobs(self) -> list[Job]:
        return []


def idle_runners() -> WorkerRunners:
    """Runners for a worker that only delivers email or is only being configured."""
    idle = IdleRunner()
    return WorkerRunners(
        ingestion=idle,
        imports=idle,
        reconciliation=idle,
        sweeper=IdleSweeper(),
        questions=idle,
        calculations=idle,
    )
