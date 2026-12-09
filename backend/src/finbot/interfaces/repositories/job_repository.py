from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol
from uuid import UUID

from finbot.domain.models.job import Job


class IJobRepository(Protocol):
    async def add(self, job: Job) -> None: ...

    async def get(self, job_id: UUID, *, for_update: bool = False) -> Job | None: ...

    async def save(self, job: Job) -> None: ...

    async def list_unfinished_for_user(self, user_id: UUID) -> Sequence[Job]: ...

    async def list_stalled(
        self, *, queued_before: datetime, started_before: datetime
    ) -> Sequence[Job]: ...
