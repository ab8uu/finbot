"""Reconciliation runs, what they covered, their matches and findings (SRS Fig 4.13).

``reconciliation_run_documents`` and ``reconciliation_run_imports`` record
exactly which documents and record sets a run compared, so a re-run with new
thresholds (UC-08 A2.11) never changes what an earlier run says it looked at.
A finding that is decided always records when, and an escalated one always
carries its case summary (brief section 1).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from finbot.domain.enums import (
    FindingType,
    MatchClass,
    MatchMethod,
    ResolutionStatus,
    RunStatus,
    Severity,
)
from finbot.domain.models.reconciliation import MAX_RESOLUTION_REASON_LENGTH
from finbot.infrastructure.database.base import Base, CreatedAtMixin, TimestampsMixin

REF_MAX_LENGTH = 100
FAILURE_REASON_MAX_LENGTH = 64


def _values_enum(enum_class: type[Any], name: str) -> Enum:
    return Enum(enum_class, name=name, values_callable=lambda members: [m.value for m in members])


run_status_enum = _values_enum(RunStatus, "run_status")
match_method_enum = _values_enum(MatchMethod, "match_method")
match_class_enum = _values_enum(MatchClass, "match_class")
finding_type_enum = _values_enum(FindingType, "finding_type")
severity_enum = _values_enum(Severity, "severity")
resolution_status_enum = _values_enum(ResolutionStatus, "resolution_status")


class ReconciliationRun(TimestampsMixin, Base):
    """One run; ``thresholds`` is what it decided with, not the current settings."""

    __tablename__ = "reconciliation_runs"
    __table_args__ = (
        CheckConstraint(
            "(status = 'FAILED') = (failure_reason IS NOT NULL)", name="failed_has_reason"
        ),
        CheckConstraint(
            "(status IN ('COMPLETED', 'FAILED')) = (completed_at IS NOT NULL)",
            name="finished_has_time",
        ),
        CheckConstraint(
            "record_count >= 0 AND entry_count >= 0 AND matched_count >= 0 AND finding_count >= 0",
            name="counts_non_negative",
        ),
        CheckConstraint("aligned_count >= 0", name="aligned_non_negative"),
        Index("ix_reconciliation_runs_user_id_requested_at", "user_id", "requested_at"),
    )

    run_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[RunStatus] = mapped_column(run_status_enum, nullable=False)
    thresholds: Mapped[dict[str, float]] = mapped_column(JSONB, nullable=False)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    record_count: Mapped[int] = mapped_column(Integer, nullable=False)
    entry_count: Mapped[int] = mapped_column(Integer, nullable=False)
    matched_count: Mapped[int] = mapped_column(Integer, nullable=False)
    finding_count: Mapped[int] = mapped_column(Integer, nullable=False)
    aligned_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    semantic_available: Mapped[bool | None] = mapped_column(Boolean)
    failure_reason: Mapped[str | None] = mapped_column(String(FAILURE_REASON_MAX_LENGTH))


class ReconciliationRunDocument(CreatedAtMixin, Base):
    """A document the run compared (brief section 7)."""

    __tablename__ = "reconciliation_run_documents"

    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("reconciliation_runs.run_id", ondelete="CASCADE"), primary_key=True
    )
    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("financial_documents.document_id", ondelete="CASCADE"), primary_key=True
    )


class ReconciliationRunImport(CreatedAtMixin, Base):
    """A record set the run compared; without it a run could not say what it covered."""

    __tablename__ = "reconciliation_run_imports"

    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("reconciliation_runs.run_id", ondelete="CASCADE"), primary_key=True
    )
    import_id: Mapped[UUID] = mapped_column(
        ForeignKey("transaction_imports.import_id", ondelete="CASCADE"), primary_key=True
    )


class MatchResult(CreatedAtMixin, Base):
    """One compared pair, its method and score (UC-08 post-condition 1)."""

    __tablename__ = "match_results"
    __table_args__ = (
        CheckConstraint("score BETWEEN 0 AND 1", name="score_in_range"),
        CheckConstraint(
            "NOT is_selected OR match_class <> 'UNMATCHED'", name="selected_is_matched"
        ),
        Index("ix_match_results_run_id", "run_id"),
    )

    match_id: Mapped[UUID] = mapped_column(primary_key=True)
    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("reconciliation_runs.run_id", ondelete="CASCADE"), nullable=False
    )
    left_ref: Mapped[str] = mapped_column(String(REF_MAX_LENGTH), nullable=False)
    right_ref: Mapped[str] = mapped_column(String(REF_MAX_LENGTH), nullable=False)
    match_method: Mapped[MatchMethod] = mapped_column(match_method_enum, nullable=False)
    match_class: Mapped[MatchClass] = mapped_column(match_class_enum, nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    reasons: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    is_selected: Mapped[bool] = mapped_column(Boolean, nullable=False)


class DiscrepancyFinding(TimestampsMixin, Base):
    """A potential discrepancy and the user's decision about it (UC-09)."""

    __tablename__ = "discrepancy_findings"
    __table_args__ = (
        CheckConstraint("confidence BETWEEN 0 AND 1", name="confidence_in_range"),
        CheckConstraint(
            "(resolution_status = 'OPEN') = (decided_at IS NULL)", name="decided_has_time"
        ),
        CheckConstraint(
            "resolution_status <> 'ACCEPTED' OR resolution_reason IS NOT NULL"
            " OR description IS NULL",
            name="accepted_has_reason",
        ),
        CheckConstraint(
            "resolution_status <> 'ESCALATED' OR escalation_payload IS NOT NULL"
            " OR description IS NULL",
            name="escalated_has_payload",
        ),
        Index("ix_discrepancy_findings_run_id", "run_id"),
    )

    finding_id: Mapped[UUID] = mapped_column(primary_key=True)
    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("reconciliation_runs.run_id", ondelete="CASCADE"), nullable=False
    )
    finding_type: Mapped[FindingType] = mapped_column(finding_type_enum, nullable=False)
    severity: Mapped[Severity] = mapped_column(severity_enum, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    comparison: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    left_ref: Mapped[str | None] = mapped_column(String(REF_MAX_LENGTH))
    record_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    match_method: Mapped[MatchMethod | None] = mapped_column(match_method_enum)
    match_score: Mapped[float | None] = mapped_column(Float)
    explained: Mapped[bool] = mapped_column(Boolean, nullable=False)
    resolution_status: Mapped[ResolutionStatus] = mapped_column(
        resolution_status_enum, nullable=False
    )
    resolution_reason: Mapped[str | None] = mapped_column(String(MAX_RESOLUTION_REASON_LENGTH))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    escalation_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
