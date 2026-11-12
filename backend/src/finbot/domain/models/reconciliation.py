"""Reconciliation runs, their match results and their findings (UC-08, UC-09).

A run is reproducible: it stores the documents and record sets it covered
and the thresholds it used (A2.11). Its match results say which pairs were
compared, by which method and with what score (post-condition 1), and its
findings say what differs and why (FR-REC-03 to FR-REC-05).

Explanations and comparisons hold amounts, dates and months only. Names and
narrations stay encrypted on the records and documents they belong to, and
are shown by reading those, so a finding never becomes a plain-text copy of
someone's bank statement.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any
from uuid import UUID

from finbot.domain.enums import (
    FindingType,
    MatchClass,
    MatchMethod,
    ResolutionStatus,
    RunStatus,
    Severity,
)
from finbot.domain.exceptions import (
    FieldValidationError,
    InvalidFindingStateError,
    InvalidRunStateError,
)

MAX_RESOLUTION_REASON_LENGTH = 1000
# Findings a user can resolve by correcting the underlying record (UC-09 step 5).
# Others are accepted or escalated: a missing record has nothing to correct.
RESOLVABLE_FINDINGS = frozenset({FindingType.INCONSISTENT_AMOUNT, FindingType.DUPLICATE})
CANCELLED_BY_CONSENT_WITHDRAWAL = "cancelled: consent withdrawn"


@dataclass(frozen=True, slots=True)
class Thresholds:
    """What a run decided with; stored on the run so it can be reproduced (A2.11).

    match_threshold     a pair scoring at least this is MATCHED
    probable_threshold  at least this (and below the match threshold) is PROBABLE
    amount_tolerance    relative difference at which an amount stops counting as close
    """

    match_threshold: float = 0.85
    probable_threshold: float = 0.60
    amount_tolerance: float = 0.10

    def __post_init__(self) -> None:
        """Refuse thresholds that cannot classify anything sensibly."""
        if not 0 < self.probable_threshold < self.match_threshold <= 1:
            raise FieldValidationError("thresholds", ["probable_below_match_within_0_and_1"])
        max_tolerance = 0.5
        if not 0 < self.amount_tolerance <= max_tolerance:
            raise FieldValidationError("thresholds.amount_tolerance", ["out_of_range"])

    def classify(self, score: float) -> MatchClass:
        """UC-08 step 7."""
        if score >= self.match_threshold:
            return MatchClass.MATCHED
        if score >= self.probable_threshold:
            return MatchClass.PROBABLE
        return MatchClass.UNMATCHED


@dataclass(frozen=True, slots=True)
class ReconciliationRun:
    """One reconciliation over chosen documents and record sets."""

    run_id: UUID
    user_id: UUID
    status: RunStatus
    thresholds: Thresholds
    document_ids: tuple[UUID, ...]
    import_ids: tuple[UUID, ...]
    requested_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    record_count: int = 0
    entry_count: int = 0
    matched_count: int = 0
    finding_count: int = 0
    # Records set aside because another import holds the same transaction (FR-REC-01).
    aligned_count: int = 0
    semantic_available: bool | None = None
    failure_reason: str | None = None

    @property
    def is_finished(self) -> bool:
        """Completed or failed; the client stops polling."""
        return self.status in {RunStatus.COMPLETED, RunStatus.FAILED}

    def started(self, now: datetime) -> ReconciliationRun:
        """A worker picked it up (again, after a retry)."""
        if self.is_finished:
            raise InvalidRunStateError("run already finished")
        return replace(self, status=RunStatus.RUNNING, started_at=now)

    def completed(
        self,
        now: datetime,
        *,
        record_count: int,
        entry_count: int,
        matched_count: int,
        finding_count: int,
        semantic_available: bool,
        aligned_count: int = 0,
    ) -> ReconciliationRun:
        """Results are stored; ``semantic_available`` False labels the report (E2.6)."""
        return replace(
            self,
            status=RunStatus.COMPLETED,
            completed_at=now,
            record_count=record_count,
            entry_count=entry_count,
            matched_count=matched_count,
            finding_count=finding_count,
            semantic_available=semantic_available,
            aligned_count=aligned_count,
        )

    def failed(self, now: datetime, reason: str) -> ReconciliationRun:
        """Given up; the reason is a stable code."""
        return replace(self, status=RunStatus.FAILED, completed_at=now, failure_reason=reason)


@dataclass(frozen=True, slots=True)
class MatchResult:
    """One compared pair: a document entry (left) and a record (right).

    ``reasons`` explains the score field by field (FR-REC-05): name
    similarity, amount difference, whether the date fell in the pay window.
    ``selected`` marks the method score that paired the month with the record
    in the run's one-to-one pairing; every other row is evidence considered.
    """

    match_id: UUID
    run_id: UUID
    left_ref: str
    right_ref: str
    method: MatchMethod
    match_class: MatchClass
    score: float
    reasons: Mapping[str, Any] | None = None
    selected: bool = False


@dataclass(frozen=True, slots=True)
class FieldComparison:
    """One row of the side-by-side view (UC-09 step 3, Qualities)."""

    field: str
    document_value: str | None
    record_value: str | None
    differs: bool


@dataclass(frozen=True, slots=True)
class DiscrepancyFinding:
    """A potential discrepancy and the user's decision about it."""

    finding_id: UUID
    run_id: UUID
    finding_type: FindingType
    severity: Severity
    confidence: float
    description: str | None
    comparison: tuple[FieldComparison, ...] = ()
    left_ref: str | None = None
    record_ids: tuple[UUID, ...] = ()
    match_method: MatchMethod | None = None
    match_score: float | None = None
    explained: bool = True
    resolution_status: ResolutionStatus = ResolutionStatus.OPEN
    resolution_reason: str | None = None
    decided_at: datetime | None = None
    escalation_payload: Mapping[str, Any] | None = field(default=None)

    @property
    def is_open(self) -> bool:
        """No decision yet; it appears in the next review (UC-09 A3.4)."""
        return self.resolution_status is ResolutionStatus.OPEN

    @property
    def is_resolvable(self) -> bool:
        """Whether correcting a record can clear it (UC-09 step 5)."""
        return self.finding_type in RESOLVABLE_FINDINGS and bool(self.record_ids)

    def accepted(self, reason: str, now: datetime) -> DiscrepancyFinding:
        """UC-09 step 6: the difference is expected, and the user says why."""
        text = reason.strip()
        if not text:
            raise FieldValidationError("reason", ["required"])
        if len(text) > MAX_RESOLUTION_REASON_LENGTH:
            raise FieldValidationError("reason", ["too_long"])
        return replace(self._decided(ResolutionStatus.ACCEPTED, now), resolution_reason=text)

    def escalated(self, payload: Mapping[str, Any], now: datetime) -> DiscrepancyFinding:
        """UC-09 step 7 and E2.7: ESCALATED with its case summary; no case is created."""
        return replace(self._decided(ResolutionStatus.ESCALATED, now), escalation_payload=payload)

    def resolved(self, now: datetime) -> DiscrepancyFinding:
        """UC-09 step 5: the corrected record no longer differs."""
        return self._decided(ResolutionStatus.RESOLVED, now)

    def rechecked(self, recheck: DiscrepancyFinding) -> DiscrepancyFinding:
        """Still different after a correction: the finding stays open with the new evidence."""
        self._require_open()
        return replace(
            self,
            severity=recheck.severity,
            confidence=recheck.confidence,
            description=recheck.description,
            comparison=recheck.comparison,
            record_ids=recheck.record_ids,
            explained=recheck.explained,
        )

    def content_cleared(self) -> DiscrepancyFinding:
        """UC-03 A2.3: the statistical record stays; the explanation and evidence go."""
        return replace(
            self,
            description=None,
            comparison=(),
            resolution_reason=None,
            escalation_payload=None,
        )

    def _decided(self, status: ResolutionStatus, now: datetime) -> DiscrepancyFinding:
        self._require_open()
        return replace(self, resolution_status=status, decided_at=now)

    def _require_open(self) -> None:
        if not self.is_open:
            raise InvalidFindingStateError(f"finding is already {self.resolution_status}")
