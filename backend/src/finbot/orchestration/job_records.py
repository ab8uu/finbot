from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from uuid import UUID

from finbot.domain.models.job import Job
from finbot.interfaces.clock import IClock
from finbot.interfaces.repositories.unit_of_work import UnitOfWorkFactory

RETRY_BASE_SECONDS = 30
QUEUED_STALL_AFTER = timedelta(minutes=2)
RUNNING_STALL_AFTER = timedelta(minutes=15)


class RunOutcome(StrEnum):
    FINISHED = "finished"
    RETRY = "retry"
    GAVE_UP = "gave_up"
    SKIPPED = "skipped"


@dataclass(frozen=True, slots=True)
class RunResult:
    outcome: RunOutcome
    retry_in_seconds: int = 0


def retry_after(job: Job) -> RunResult:
    return RunResult(RunOutcome.RETRY, RETRY_BASE_SECONDS * job.attempt_count)


async def start_job(unit_of_work: UnitOfWorkFactory, clock: IClock, job_id: UUID) -> Job | None:
    async with unit_of_work() as unit:
        job = await unit.jobs.get(job_id, for_update=True)
        if job is None or job.is_finished:
            return None
        started = job.started(clock.now())
        await unit.jobs.save(started)
        await unit.commit()
        return started


async def finish_job(
    unit_of_work: UnitOfWorkFactory, clock: IClock, job: Job, *, error: str | None = None
) -> None:
    now = clock.now()
    async with unit_of_work() as unit:
        await unit.jobs.save(job.succeeded(now) if error is None else job.failed(now, error))
        await unit.commit()


class JobSweeper:
    def __init__(self, unit_of_work: UnitOfWorkFactory, clock: IClock) -> None:
        self._unit_of_work = unit_of_work
        self._clock = clock

    async def stalled_jobs(self) -> list[Job]:
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            stalled = await unit.jobs.list_stalled(
                queued_before=now - QUEUED_STALL_AFTER, started_before=now - RUNNING_STALL_AFTER
            )
        return list(stalled)
