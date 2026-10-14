"""A background job as recorded in the ``jobs`` table (brief section 7).

The queue schedules work; this record says what was asked for, how far it
got, how many attempts it took and why it failed, so a worker restart can
resume from the database rather than lose work held only in Redis.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from finbot.domain.enums import JobStatus, JobType

# Every background job is tried three times before it is given up.
MAX_JOB_ATTEMPTS = 3
# UC-04 E3.4: OCR (and masking, UC-05 E1.2) is tried three times before rejection.
MAX_INGESTION_ATTEMPTS = MAX_JOB_ATTEMPTS
CANCELLED_BY_CONSENT_WITHDRAWAL = "cancelled: consent withdrawn"


@dataclass(frozen=True, slots=True)
class Job:
    """One unit of background work about one subject (for ingestion, a document)."""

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
        """Succeeded or failed for good; nothing more will run."""
        return self.status in {JobStatus.SUCCEEDED, JobStatus.FAILED}

    def started(self, now: datetime) -> Job:
        """A worker picked it up; this is attempt ``attempt_count``."""
        return replace(
            self, status=JobStatus.RUNNING, attempt_count=self.attempt_count + 1, started_at=now
        )

    def retrying(self, error: str) -> Job:
        """This attempt failed in a way worth retrying; back in the queue."""
        return replace(self, status=JobStatus.QUEUED, last_error=error)

    def succeeded(self, now: datetime) -> Job:
        """Done."""
        return replace(self, status=JobStatus.SUCCEEDED, finished_at=now, last_error=None)

    def failed(self, now: datetime, error: str) -> Job:
        """Given up, with the reason kept for operators and the audit trail."""
        return replace(self, status=JobStatus.FAILED, finished_at=now, last_error=error)
