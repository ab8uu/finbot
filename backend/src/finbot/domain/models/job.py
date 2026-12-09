from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from finbot.domain.enums import JobStatus, JobType

MAX_JOB_ATTEMPTS = 3
MAX_INGESTION_ATTEMPTS = MAX_JOB_ATTEMPTS
CANCELLED_BY_CONSENT_WITHDRAWAL = "cancelled: consent withdrawn"


@dataclass(frozen=True, slots=True)
class Job:
    job_id: UUID
    job_type: JobType
    subject_id: UUID
    user_id: UUID
    status: JobStatus
    queued_at: datetime
    attempt_count: int = 0
    last_error: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None

    @property
    def is_finished(self) -> bool:
        return self.status in {JobStatus.SUCCEEDED, JobStatus.FAILED}

    def started(self, now: datetime) -> Job:
        return replace(
            self, status=JobStatus.RUNNING, attempt_count=self.attempt_count + 1, started_at=now
        )

    def retrying(self, error: str) -> Job:
        return replace(self, status=JobStatus.QUEUED, last_error=error)

    def succeeded(self, now: datetime) -> Job:
        return replace(self, status=JobStatus.SUCCEEDED, finished_at=now, last_error=None)

    def failed(self, now: datetime, error: str) -> Job:
        return replace(self, status=JobStatus.FAILED, finished_at=now, last_error=error)
