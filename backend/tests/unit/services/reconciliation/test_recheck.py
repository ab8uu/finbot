"""UC-09 step 5 and A2.5: only the affected finding is re-checked after a correction."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from uuid import uuid4

import pytest

from finbot.domain.enums import FindingType, MatchMethod, Severity
from finbot.domain.models.reconciliation import DiscrepancyFinding, FieldComparison
from finbot.services.reconciliation.recheck import recheck
from tests.unit.services.reconciliation.builders import NET, record


def _inconsistent() -> DiscrepancyFinding:
    return DiscrepancyFinding(
        finding_id=uuid4(),
        run_id=uuid4(),
        finding_type=FindingType.INCONSISTENT_AMOUNT,
        severity=Severity.MEDIUM,
        confidence=0.89,
        description="old",
        comparison=(
            FieldComparison("amount", str(NET), "251166.00", differs=True),
            FieldComparison("period", "2026-03", "2026-03-28", differs=False),
        ),
        record_ids=(uuid4(),),
        match_method=MatchMethod.FUZZY,
        match_score=0.89,
    )


def _duplicate(copies: int) -> DiscrepancyFinding:
    return DiscrepancyFinding(
        finding_id=uuid4(),
        run_id=uuid4(),
        finding_type=FindingType.DUPLICATE,
        severity=Severity.MEDIUM,
        confidence=0.95,
        description="old",
        comparison=(
            FieldComparison("copies", "1", str(copies), differs=True),
            FieldComparison("amount", str(NET), str(NET), differs=False),
        ),
        record_ids=tuple(uuid4() for _ in range(copies)),
    )


def test_a_corrected_amount_that_now_agrees_resolves_the_finding() -> None:
    outcome = recheck(_inconsistent(), [record(amount=NET)])

    assert (outcome.resolved, outcome.recheck) == (True, None)


def test_a_corrected_amount_that_still_differs_keeps_the_finding_open_with_new_evidence() -> None:
    outcome = recheck(_inconsistent(), [record(amount=NET - Decimal(100))])

    assert outcome.recheck is not None
    assert (
        outcome.resolved,
        outcome.recheck.severity,
        outcome.recheck.comparison[0].record_value,
    ) == (
        False,
        Severity.LOW,
        "261066.00",
    )


def test_a_recheck_without_the_pairing_method_is_unexplained() -> None:
    finding = replace(_inconsistent(), match_method=None, match_score=None)

    outcome = recheck(finding, [record(amount=NET - Decimal(100))])

    assert outcome.recheck is not None
    assert (outcome.recheck.explained, outcome.recheck.description) == (False, None)


def test_a_finding_whose_record_is_gone_cannot_be_re_explained() -> None:
    outcome = recheck(_inconsistent(), [])

    assert outcome.recheck is not None
    assert (outcome.resolved, outcome.recheck.explained) == (False, False)


def test_removing_the_extra_copy_resolves_a_duplicate() -> None:
    assert recheck(_duplicate(2), [record()]).resolved is True


def test_a_duplicate_with_copies_left_stays_open_and_counts_them() -> None:
    remaining = [record(), record()]

    outcome = recheck(_duplicate(3), remaining)

    assert outcome.recheck is not None
    assert (outcome.recheck.record_ids, outcome.recheck.comparison[0].record_value) == (
        tuple(r.record_id for r in remaining),
        "2",
    )


@pytest.mark.parametrize(
    "finding_type",
    [FindingType.MISSING, FindingType.TAX_FIELD_MISMATCH, FindingType.UNUSUAL_PATTERN],
)
def test_other_findings_are_not_resolved_by_correcting_a_record(finding_type: FindingType) -> None:
    finding = replace(_inconsistent(), finding_type=finding_type)

    with pytest.raises(ValueError, match="cannot be resolved"):
        recheck(finding, [record()])
