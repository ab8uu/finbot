"""Request and response bodies for reconciliation runs and findings (UC-08, UC-09)."""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from finbot.application.reconciliation_views import FindingDetail, PairedMonth, RunReport
from finbot.domain.enums import (
    DocumentType,
    FindingType,
    MatchClass,
    MatchMethod,
    ResolutionStatus,
    RunStatus,
    Severity,
)
from finbot.domain.models.reconciliation import (
    MAX_RESOLUTION_REASON_LENGTH,
    DiscrepancyFinding,
    FieldComparison,
    ReconciliationRun,
    Thresholds,
)
from finbot.services.reconciliation.explanations import INVOICE_PREFIX, PAYMENT_PREFIX
from finbot.services.reconciliation.matching import CandidateRecord

MAX_RUN_SOURCES = 20
DEFAULTS = Thresholds()

Reason = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_RESOLUTION_REASON_LENGTH),
]
Money = Annotated[Decimal, Field(max_digits=18, decimal_places=2)]

_MONTH = re.compile(r"^\d{4}-\d{2}$")


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ThresholdsBody(_Request):
    """What a run decides with (A2.11); checked as a whole when the run is requested."""

    match_threshold: float = Field(default=DEFAULTS.match_threshold, gt=0, le=1)
    probable_threshold: float = Field(default=DEFAULTS.probable_threshold, gt=0, le=1)
    amount_tolerance: float = Field(default=DEFAULTS.amount_tolerance, gt=0, le=1)

    def to_thresholds(self) -> Thresholds:
        """The domain thresholds, which refuse combinations that cannot classify."""
        return Thresholds(self.match_threshold, self.probable_threshold, self.amount_tolerance)

    @classmethod
    def of(cls, thresholds: Thresholds) -> ThresholdsBody:
        """Copy domain thresholds."""
        return cls(
            match_threshold=thresholds.match_threshold,
            probable_threshold=thresholds.probable_threshold,
            amount_tolerance=thresholds.amount_tolerance,
        )


class RunRequest(_Request):
    """UC-08 step 3: the documents and record sets to compare, and the thresholds."""

    document_ids: list[UUID] = Field(min_length=1, max_length=MAX_RUN_SOURCES)
    import_ids: list[UUID] = Field(min_length=1, max_length=MAX_RUN_SOURCES)
    thresholds: ThresholdsBody = Field(default_factory=ThresholdsBody)


class RerunRequest(_Request):
    """A2.11: the same choice as an earlier run, with new thresholds."""

    thresholds: ThresholdsBody


class AcceptRequest(_Request):
    """UC-09 step 6: why the difference is expected."""

    reason: Reason


class ResolveRequest(_Request):
    """UC-09 step 5: a corrected amount for one record, or removing one duplicate copy."""

    record_id: UUID
    amount: Money | None = None
    remove: bool = False


class RunResponse(BaseModel):
    """A run's state and counts; ``semantic_available`` False labels the report (E2.6)."""

    run_id: UUID
    status: RunStatus
    thresholds: ThresholdsBody
    document_ids: list[UUID]
    import_ids: list[UUID]
    requested_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    record_count: int
    entry_count: int
    matched_count: int
    finding_count: int
    aligned_count: int
    semantic_available: bool | None
    failure_reason: str | None

    @classmethod
    def of(cls, run: ReconciliationRun) -> RunResponse:
        """Project a run onto its public fields."""
        return cls(
            run_id=run.run_id,
            status=run.status,
            thresholds=ThresholdsBody.of(run.thresholds),
            document_ids=list(run.document_ids),
            import_ids=list(run.import_ids),
            requested_at=run.requested_at,
            started_at=run.started_at,
            completed_at=run.completed_at,
            record_count=run.record_count,
            entry_count=run.entry_count,
            matched_count=run.matched_count,
            finding_count=run.finding_count,
            aligned_count=run.aligned_count,
            semantic_available=run.semantic_available,
            failure_reason=run.failure_reason,
        )


class ComparisonResponse(BaseModel):
    """One row of the side-by-side view."""

    field: str
    document_value: str | None
    record_value: str | None
    differs: bool

    @classmethod
    def of(cls, row: FieldComparison) -> ComparisonResponse:
        """Copy a comparison row."""
        return cls(
            field=row.field,
            document_value=row.document_value,
            record_value=row.record_value,
            differs=row.differs,
        )


class FindingResponse(BaseModel):
    """A potential discrepancy, its explanation (or the label that it has none) and decision."""

    finding_id: UUID
    run_id: UUID
    finding_type: FindingType
    severity: Severity
    confidence: float
    explanation: str | None
    explained: bool
    period: str | None
    comparison: list[ComparisonResponse]
    record_ids: list[UUID]
    match_method: MatchMethod | None
    match_score: float | None
    resolvable: bool
    resolution_status: ResolutionStatus
    resolution_reason: str | None
    decided_at: datetime | None
    case_summary: dict[str, Any] | None

    @classmethod
    def of(cls, finding: DiscrepancyFinding) -> FindingResponse:
        """Copy a finding."""
        period = None
        if finding.left_ref is not None and ":" in finding.left_ref:
            candidate = finding.left_ref.split(":", 1)[1]
            # A month, "payment <date>" or "invoice <number>"; a field name is no period.
            entry_label = candidate.startswith((PAYMENT_PREFIX, INVOICE_PREFIX))
            period = candidate if _MONTH.match(candidate) or entry_label else None
        return cls(
            finding_id=finding.finding_id,
            run_id=finding.run_id,
            finding_type=finding.finding_type,
            severity=finding.severity,
            confidence=finding.confidence,
            explanation=finding.description,
            explained=finding.explained,
            period=period,
            comparison=[ComparisonResponse.of(row) for row in finding.comparison],
            record_ids=list(finding.record_ids),
            match_method=finding.match_method,
            match_score=finding.match_score,
            resolvable=finding.is_resolvable and finding.is_open,
            resolution_status=finding.resolution_status,
            resolution_reason=finding.resolution_reason,
            decided_at=finding.decided_at,
            case_summary=dict(finding.escalation_payload) if finding.escalation_payload else None,
        )


class RecordResponse(BaseModel):
    """An imported record as its owner sees it."""

    record_id: UUID
    row_number: int
    record_date: date
    amount: Decimal
    description: str
    counterparty: str | None
    reference: str | None

    @classmethod
    def of(cls, record: CandidateRecord) -> RecordResponse:
        """Copy an opened record."""
        return cls(
            record_id=record.record_id,
            row_number=record.row_number,
            record_date=record.record_date,
            amount=record.amount,
            description=record.description,
            counterparty=record.counterparty,
            reference=record.reference,
        )


class PairedMonthResponse(BaseModel):
    """A certified month and the record that paid it."""

    document_id: UUID
    period: str
    record_id: UUID
    record: RecordResponse | None
    match_method: MatchMethod
    score: float
    match_class: MatchClass

    @classmethod
    def of(cls, paired: PairedMonth) -> PairedMonthResponse:
        """Copy a paired month; the record is None once it no longer exists."""
        return cls(
            document_id=paired.document_id,
            period=paired.period,
            record_id=paired.record_id,
            record=RecordResponse.of(paired.record) if paired.record is not None else None,
            match_method=paired.method,
            score=paired.score,
            match_class=paired.match_class,
        )


class RunReportResponse(BaseModel):
    """UC-08 step 11: the run, its findings most severe first, and every paired month."""

    run: RunResponse
    findings: list[FindingResponse]
    paired: list[PairedMonthResponse]
    all_matched: bool

    @classmethod
    def of(cls, report: RunReport) -> RunReportResponse:
        """A completed run with no findings reports that everything matched (A1.8)."""
        return cls(
            run=RunResponse.of(report.run),
            findings=[FindingResponse.of(finding) for finding in report.findings],
            paired=[PairedMonthResponse.of(paired) for paired in report.paired],
            all_matched=report.run.status is RunStatus.COMPLETED and not report.findings,
        )


class CertificateResponse(BaseModel):
    """The document's side of the comparison: who paid or was paid, and for which year."""

    document_id: UUID
    document_type: DocumentType
    tax_year: int
    party: str | None


class FindingDetailResponse(BaseModel):
    """UC-09 step 3: the finding, the records compared, and the certificate beside them."""

    finding: FindingResponse
    records: list[RecordResponse]
    missing_record_ids: list[UUID]
    certificate: CertificateResponse | None
    thresholds: ThresholdsBody

    @classmethod
    def of(cls, detail: FindingDetail) -> FindingDetailResponse:
        """Copy a finding detail."""
        certificate = detail.certificate
        return cls(
            finding=FindingResponse.of(detail.finding),
            records=[RecordResponse.of(record) for record in detail.records],
            missing_record_ids=list(detail.missing_record_ids),
            certificate=(
                CertificateResponse(
                    document_id=certificate.document_id,
                    document_type=certificate.document_type,
                    tax_year=certificate.tax_year,
                    party=certificate.party,
                )
                if certificate is not None
                else None
            ),
            thresholds=ThresholdsBody.of(detail.run.thresholds),
        )
