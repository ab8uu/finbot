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
RESOLVABLE_FINDINGS = frozenset({FindingType.INCONSISTENT_AMOUNT, FindingType.DUPLICATE})
CANCELLED_BY_CONSENT_WITHDRAWAL = "cancelled: consent withdrawn"


@dataclass(frozen=True, slots=True)
class Thresholds:
    match_threshold: float = 0.85
    probable_threshold: float = 0.60
    amount_tolerance: float = 0.10

    def __post_init__(self) -> None:
        if not 0 < self.probable_threshold < self.match_threshold <= 1:
            raise FieldValidationError("thresholds", ["probable_below_match_within_0_and_1"])
        max_tolerance = 0.5
        if not 0 < self.amount_tolerance <= max_tolerance:
            raise FieldValidationError("thresholds.amount_tolerance", ["out_of_range"])

    def classify(self, score: float) -> MatchClass:
        if score >= self.match_threshold:
            return MatchClass.MATCHED
        if score >= self.probable_threshold:
            return MatchClass.PROBABLE
        return MatchClass.UNMATCHED


@dataclass(frozen=True, slots=True)
class ReconciliationRun:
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
    aligned_count: int = 0
    semantic_available: bool | None = None
    failure_reason: str | None = None

    @property
    def is_finished(self) -> bool:
        return self.status in {RunStatus.COMPLETED, RunStatus.FAILED}

    def started(self, now: datetime) -> ReconciliationRun:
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
        return replace(self, status=RunStatus.FAILED, completed_at=now, failure_reason=reason)


@dataclass(frozen=True, slots=True)
class MatchResult:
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
    field: str
    document_value: str | None
    record_value: str | None
    differs: bool


@dataclass(frozen=True, slots=True)
class DiscrepancyFinding:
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
        return self.resolution_status is ResolutionStatus.OPEN

    @property
    def is_resolvable(self) -> bool:
        return self.finding_type in RESOLVABLE_FINDINGS and bool(self.record_ids)

    def accepted(self, reason: str, now: datetime) -> DiscrepancyFinding:
        text = reason.strip()
        if not text:
            raise FieldValidationError("reason", ["required"])
        if len(text) > MAX_RESOLUTION_REASON_LENGTH:
            raise FieldValidationError("reason", ["too_long"])
        return replace(self._decided(ResolutionStatus.ACCEPTED, now), resolution_reason=text)

    def escalated(self, payload: Mapping[str, Any], now: datetime) -> DiscrepancyFinding:
        return replace(self._decided(ResolutionStatus.ESCALATED, now), escalation_payload=payload)

    def resolved(self, now: datetime) -> DiscrepancyFinding:
        return self._decided(ResolutionStatus.RESOLVED, now)

    def rechecked(self, recheck: DiscrepancyFinding) -> DiscrepancyFinding:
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
