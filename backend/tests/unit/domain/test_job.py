"""A job records its attempts so a worker restart can resume from the database."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from finbot.domain.enums import JobStatus, JobType
from finbot.domain.models.job import Job

NOW = datetime(2026, 10, 13, 9, 0, tzinfo=UTC)


def _job() -> Job:
    return Job(
        job_id=uuid4(),
        job_type=JobType.DOCUMENT_INGESTION,
        subject_id=uuid4(),
        user_id=uuid4(),
        status=JobStatus.QUEUED,
        queued_at=NOW,
    )


def test_each_start_counts_an_attempt() -> None:
    job = _job().started(NOW).retrying("ocr_failed").started(NOW)

    assert (job.status, job.attempt_count) == (JobStatus.RUNNING, 2)


def test_a_retry_keeps_the_last_error() -> None:
    job = _job().started(NOW).retrying("ocr_failed")

    assert (job.status, job.last_error, job.is_finished) == (JobStatus.QUEUED, "ocr_failed", False)


def test_success_finishes_the_job_and_clears_the_error() -> None:
    later = NOW + timedelta(seconds=20)

    job = _job().started(NOW).retrying("x").started(NOW).succeeded(later)

    assert (job.status, job.finished_at, job.last_error, job.is_finished) == (
        JobStatus.SUCCEEDED,
        later,
        None,
        True,
    )


def test_failure_finishes_the_job_with_its_reason() -> None:
    job = _job().started(NOW).failed(NOW, "masking_failed")

    assert (job.status, job.last_error, job.is_finished) == (
        JobStatus.FAILED,
        "masking_failed",
        True,
    )
