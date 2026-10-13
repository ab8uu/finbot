"""``jobs`` (brief section 7): the durable record of background work."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Index, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from finbot.domain.enums import JobStatus, JobType
from finbot.infrastructure.database.base import Base, TimestampsMixin

job_type_enum = Enum(JobType, name="job_type", values_callable=lambda m: [x.value for x in m])
job_status_enum = Enum(JobStatus, name="job_status", values_callable=lambda m: [x.value for x in m])


class Job(TimestampsMixin, Base):
    """One job; ``subject_id`` is the document (or, later, the run) it works on."""

    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint("attempt_count >= 0", name="attempt_count_non_negative"),
        Index("ix_jobs_subject_id", "subject_id"),
        Index("ix_jobs_user_id_status", "user_id", "status"),
    )

    job_id: Mapped[UUID] = mapped_column(primary_key=True)
    job_type: Mapped[JobType] = mapped_column(job_type_enum, nullable=False)
    subject_id: Mapped[UUID] = mapped_column(nullable=False)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[JobStatus] = mapped_column(job_status_enum, nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text)
    queued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
