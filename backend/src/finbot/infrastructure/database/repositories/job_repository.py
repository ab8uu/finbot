"""IJobRepository over PostgreSQL."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from finbot.domain.enums import JobStatus
from finbot.domain.models.job import Job
from finbot.infrastructure.database.tables import job as tables


class SqlJobRepository:
    """Background job records."""

    def __init__(self, session: AsyncSession) -> None:
        """Operates inside the unit of work's session and transaction."""
        self._session = session

    async def add(self, job: Job) -> None:
        """Record a newly queued job."""
        row = tables.Job(job_id=job.job_id)
        _copy(job, row)
        self._session.add(row)
        await self._session.flush()

    async def get(self, job_id: UUID, *, for_update: bool = False) -> Job | None:
        """One job, optionally locked so two workers cannot both run it."""
        row = await self._row(job_id, for_update=for_update)
        return _to_job(row) if row is not None else None

    async def save(self, job: Job) -> None:
        """Persist the job's new status."""
        row = await self._row(job.job_id, for_update=False)
        if row is None:
            raise LookupError("job to save does not exist")
        _copy(job, row)
        await self._session.flush()

    async def list_unfinished_for_user(self, user_id: UUID) -> Sequence[Job]:
        """Queued or running jobs of the user."""
        statement = select(tables.Job).where(
            tables.Job.user_id == user_id,
            tables.Job.status.in_((JobStatus.QUEUED, JobStatus.RUNNING)),
        )
        return [_to_job(row) for row in (await self._session.execute(statement)).scalars()]

    async def list_stalled(
        self, *, queued_before: datetime, started_before: datetime
    ) -> Sequence[Job]:
        """Queued too long, or running too long."""
        statement = select(tables.Job).where(
            or_(
                and_(tables.Job.status == JobStatus.QUEUED, tables.Job.queued_at < queued_before),
                and_(
                    tables.Job.status == JobStatus.RUNNING, tables.Job.started_at < started_before
                ),
            )
        )
        return [_to_job(row) for row in (await self._session.execute(statement)).scalars()]

    async def _row(self, job_id: UUID, *, for_update: bool) -> tables.Job | None:
        statement = select(tables.Job).where(tables.Job.job_id == job_id)
        if for_update:
            statement = statement.with_for_update()
        return (await self._session.execute(statement)).scalar_one_or_none()


def _copy(job: Job, row: tables.Job) -> None:
    row.job_type = job.job_type
    row.subject_id = job.subject_id
    row.user_id = job.user_id
    row.status = job.status
    row.attempt_count = job.attempt_count
    row.last_error = job.last_error
    row.queued_at = job.queued_at
    row.started_at = job.started_at
    row.finished_at = job.finished_at


def _to_job(row: tables.Job) -> Job:
    return Job(
        job_id=row.job_id,
        job_type=row.job_type,
        subject_id=row.subject_id,
        user_id=row.user_id,
        status=row.status,
        queued_at=row.queued_at,
        attempt_count=row.attempt_count,
        last_error=row.last_error,
        started_at=row.started_at,
        finished_at=row.finished_at,
    )
