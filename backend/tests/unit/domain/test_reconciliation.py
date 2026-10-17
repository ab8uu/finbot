"""UC-08 and UC-09: thresholds, run bookkeeping and the finding decisions."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from finbot.domain.enums import (
    FindingType,
    MatchClass,
    ResolutionStatus,
    RunStatus,
    Severity,
)
from finbot.domain.exceptions import (
    FieldValidationError,
    InvalidFindingStateError,
    InvalidRunStateError,
)
from finbot.domain.models.reconciliation import (
    MAX_RESOLUTION_REASON_LENGTH,
    DiscrepancyFinding,
    FieldComparison,
    ReconciliationRun,
    Thresholds,
)

NOW = datetime(2026, 10, 13, 9, 0, tzinfo=UTC)


def _finding(finding_type: FindingType = FindingType.INCONSISTENT_AMOUNT) -> DiscrepancyFinding:
    return DiscrepancyFinding(
        finding_id=uuid4(),
        run_id=uuid4(),
        finding_type=finding_type,
        severity=Severity.MEDIUM,
        confidence=0.9,
        description="The credit is Rs 10,000.00 less than the certified net pay.",
        comparison=(FieldComparison("amount", "261166.00", "251166.00", differs=True),),
        record_ids=(uuid4(),),
    )


def _run() -> ReconciliationRun:
    return ReconciliationRun(
        run_id=uuid4(),
        user_id=uuid4(),
        status=RunStatus.QUEUED,
        thresholds=Thresholds(),
        document_ids=(uuid4(),),
        import_ids=(uuid4(),),
        requested_at=NOW,
    )


@pytest.mark.parametrize(
    ("score", "expected"),
    [
        (1.0, MatchClass.MATCHED),
        (0.85, MatchClass.MATCHED),
        (0.8499, MatchClass.PROBABLE),
        (0.60, MatchClass.PROBABLE),
        (0.5999, MatchClass.UNMATCHED),
        (0.0, MatchClass.UNMATCHED),
    ],
)
def test_scores_are_classified_at_the_threshold_boundaries(
    score: float, expected: MatchClass
) -> None:
    assert Thresholds().classify(score) is expected


@pytest.mark.parametrize(("match", "probable"), [(0.6, 0.6), (0.5, 0.7), (1.1, 0.5), (0.8, 0.0)])
def test_thresholds_must_be_ordered_within_zero_and_one(match: float, probable: float) -> None:
    with pytest.raises(FieldValidationError):
        Thresholds(match_threshold=match, probable_threshold=probable)


@pytest.mark.parametrize("tolerance", [0.0, -0.1, 0.51])
def test_the_amount_tolerance_is_bounded(tolerance: float) -> None:
    with pytest.raises(FieldValidationError):
        Thresholds(amount_tolerance=tolerance)


def test_a_completed_run_records_its_counts_and_matcher_availability() -> None:
    completed = (
        _run()
        .started(NOW)
        .completed(
            NOW,
            record_count=36,
            entry_count=12,
            matched_count=11,
            finding_count=3,
            semantic_available=False,
        )
    )

    assert completed.status is RunStatus.COMPLETED
    assert (completed.record_count, completed.finding_count) == (36, 3)
    assert completed.semantic_available is False


def test_a_finished_run_cannot_start_again() -> None:
    failed = _run().failed(NOW, "processing_failed")

    with pytest.raises(InvalidRunStateError):
        failed.started(NOW)


def test_accepting_records_the_reason() -> None:
    accepted = _finding().accepted("  Arrears paid in cash.  ", NOW)

    assert accepted.resolution_status is ResolutionStatus.ACCEPTED
    assert (accepted.resolution_reason, accepted.decided_at) == ("Arrears paid in cash.", NOW)


@pytest.mark.parametrize(
    ("reason", "code"),
    [("   ", "required"), ("x" * (MAX_RESOLUTION_REASON_LENGTH + 1), "too_long")],
)
def test_accepting_needs_a_reason(reason: str, code: str) -> None:
    with pytest.raises(FieldValidationError) as refused:
        _finding().accepted(reason, NOW)

    assert refused.value.reasons == [code]


def test_escalating_stores_the_case_summary() -> None:
    escalated = _finding().escalated({"finding_type": "INCONSISTENT_AMOUNT"}, NOW)

    assert escalated.resolution_status is ResolutionStatus.ESCALATED
    assert escalated.escalation_payload == {"finding_type": "INCONSISTENT_AMOUNT"}


def test_a_decided_finding_cannot_be_decided_again() -> None:
    resolved = _finding().resolved(NOW)

    with pytest.raises(InvalidFindingStateError):
        resolved.accepted("changed my mind", NOW)


@pytest.mark.parametrize(
    ("finding_type", "resolvable"),
    [
        (FindingType.INCONSISTENT_AMOUNT, True),
        (FindingType.DUPLICATE, True),
        (FindingType.MISSING, False),
        (FindingType.TAX_FIELD_MISMATCH, False),
        (FindingType.UNUSUAL_PATTERN, False),
    ],
)
def test_only_findings_with_a_record_to_correct_are_resolvable(
    finding_type: FindingType, resolvable: bool
) -> None:
    assert _finding(finding_type).is_resolvable is resolvable


def test_a_recheck_keeps_the_finding_open_with_new_evidence() -> None:
    finding = _finding()
    evidence = (FieldComparison("amount", "261166.00", "256166.00", differs=True),)
    recheck = replace(_finding(), comparison=evidence)

    rechecked = finding.rechecked(recheck)

    assert rechecked.is_open
    assert (rechecked.finding_id, rechecked.comparison) == (finding.finding_id, evidence)


def test_clearing_content_keeps_the_statistics() -> None:
    escalated = _finding().escalated({"finding_type": "INCONSISTENT_AMOUNT"}, NOW)

    cleared = escalated.content_cleared()

    assert (cleared.description, cleared.comparison, cleared.escalation_payload) == (None, (), None)
    assert (cleared.finding_type, cleared.severity, cleared.resolution_status) == (
        FindingType.INCONSISTENT_AMOUNT,
        Severity.MEDIUM,
        ResolutionStatus.ESCALATED,
    )
