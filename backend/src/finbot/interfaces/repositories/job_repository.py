"""Contract for the durable record of background jobs."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from finbot.domain.models.job import Job


class IJobRepository(Protocol):
    """Jobs, inside the caller's unit of work."""

    async def add(self, job: Job) -> None:
        """Record a newly queued job."""
        ...

    async def get(self, job_id: UUID, *, for_update: bool = False) -> Job | None:
        """One job, or None. Lock it when a worker is about to run it."""
        ...

    async def save(self, job: Job) -> None:
        """Persist the job's new status."""
        ...

    async def list_unfinished_for_user(self, user_id: UUID) -> Sequence[Job]:
        """Queued or running jobs, which consent withdrawal cancels."""
        ...
