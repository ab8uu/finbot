"""UC-08 step 11 and UC-09: the report, one finding side by side, and each decision."""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

import pytest

from finbot.application.finding_service import CASE_DEFERRED, RecordCorrection
from finbot.domain.enums import AuditAction, FindingType, ResolutionStatus, Severity
from finbot.domain.exceptions import (
    FieldValidationError,
    FindingNotFoundError,
    InvalidFindingStateError,
)
from finbot.domain.models.reconciliation import DiscrepancyFinding
from finbot.domain.models.user import User
from tests.fakes.reconciliation import ReconciliationHarness

NET = Decimal("261166.00")


async def _finding(
    m3: ReconciliationHarness, finding_type: FindingType
) -> tuple[User, DiscrepancyFinding]:
    user, run = await m3.demo_run()
    report = await m3.queries.report(user.user_id, run.run_id)
    return user, next(f for f in report.findings if f.finding_type is finding_type)


def _actions(m3: ReconciliationHarness) -> list[AuditAction]:
    return [entry.action for entry in m3.harness.store.state.audit]


async def test_the_report_lists_findings_most_severe_first(m3: ReconciliationHarness) -> None:
    user, run = await m3.demo_run()

    report = await m3.queries.report(user.user_id, run.run_id)

    assert [f.severity for f in report.findings] == [
        Severity.HIGH,
        Severity.MEDIUM,
        Severity.MEDIUM,
    ]


async def test_the_report_shows_which_record_paid_each_month(m3: ReconciliationHarness) -> None:
    user, run = await m3.demo_run()

    report = await m3.queries.report(user.user_id, run.run_id)

    july = report.paired[0]
    assert (len(report.paired), july.period, july.record is not None) == (11, "2025-07", True)
    assert july.record is not None
    assert july.record.counterparty == "ZARNAB TEXTILE MILLS PVT LTD"


async def test_a_finding_shows_its_records_beside_the_certificate(
    m3: ReconciliationHarness,
) -> None:
    user, finding = await _finding(m3, FindingType.INCONSISTENT_AMOUNT)

    detail = await m3.queries.finding(user.user_id, finding.finding_id)

    assert detail.certificate is not None
    assert (detail.records[0].amount, detail.certificate.employer, detail.certificate.tax_year) == (
        Decimal("251166.00"),
        "Zarnab Textile Mills (Private) Limited",
        2026,
    )


async def test_another_users_finding_is_not_found(m3: ReconciliationHarness) -> None:
    _, finding = await _finding(m3, FindingType.MISSING)

    with pytest.raises(FindingNotFoundError):
        await m3.queries.finding(uuid4(), finding.finding_id)


async def test_accepting_records_the_users_reason(m3: ReconciliationHarness) -> None:
    user, finding = await _finding(m3, FindingType.MISSING)

    accepted = await m3.findings.accept(
        user.user_id, finding.finding_id, "Unpaid leave in November."
    )

    assert (accepted.resolution_status, accepted.resolution_reason, _actions(m3)[-1]) == (
        ResolutionStatus.ACCEPTED,
        "Unpaid leave in November.",
        AuditAction.FINDING_ACCEPTED,
    )


async def test_accepting_without_a_reason_is_refused(m3: ReconciliationHarness) -> None:
    user, finding = await _finding(m3, FindingType.MISSING)

    with pytest.raises(FieldValidationError):
        await m3.findings.accept(user.user_id, finding.finding_id, "   ")


async def test_a_decided_finding_cannot_be_decided_again(m3: ReconciliationHarness) -> None:
    user, finding = await _finding(m3, FindingType.MISSING)
    await m3.findings.accept(user.user_id, finding.finding_id, "Unpaid leave.")

    with pytest.raises(InvalidFindingStateError):
        await m3.findings.escalate(user.user_id, finding.finding_id)


async def test_escalating_stores_the_case_summary_and_creates_no_case(
    m3: ReconciliationHarness,
) -> None:
    user, finding = await _finding(m3, FindingType.INCONSISTENT_AMOUNT)

    escalated = await m3.findings.escalate(user.user_id, finding.finding_id)

    payload = escalated.escalation_payload
    assert payload is not None
    assert (escalated.resolution_status, payload["case"], payload["evidence"][0]["amount"]) == (
        ResolutionStatus.ESCALATED,
        CASE_DEFERRED,
        "251166.00",
    )


async def test_correcting_the_amount_to_the_certified_one_resolves_the_finding(
    m3: ReconciliationHarness,
) -> None:
    user, finding = await _finding(m3, FindingType.INCONSISTENT_AMOUNT)
    (record_id,) = finding.record_ids

    resolved = await m3.findings.resolve(
        user.user_id, finding.finding_id, RecordCorrection(record_id, amount=NET)
    )

    stored = m3.harness.store.state.reconciliation.records[record_id]
    assert (resolved.resolution_status, stored.amount) == (ResolutionStatus.RESOLVED, NET)
    assert _actions(m3)[-2:] == [
        AuditAction.TRANSACTION_RECORD_CORRECTED,
        AuditAction.FINDING_RESOLVED,
    ]


async def test_a_correction_that_still_differs_keeps_the_finding_open(
    m3: ReconciliationHarness,
) -> None:
    user, finding = await _finding(m3, FindingType.INCONSISTENT_AMOUNT)
    (record_id,) = finding.record_ids

    rechecked = await m3.findings.resolve(
        user.user_id, finding.finding_id, RecordCorrection(record_id, amount=NET - 1)
    )

    assert (
        rechecked.resolution_status,
        rechecked.severity,
        rechecked.comparison[0].record_value,
    ) == (
        ResolutionStatus.OPEN,
        Severity.LOW,
        "261165.00",
    )


async def test_removing_the_extra_copy_resolves_a_duplicate(m3: ReconciliationHarness) -> None:
    user, finding = await _finding(m3, FindingType.DUPLICATE)
    extra = finding.record_ids[1]

    resolved = await m3.findings.resolve(
        user.user_id, finding.finding_id, RecordCorrection(extra, remove=True)
    )

    assert resolved.resolution_status is ResolutionStatus.RESOLVED
    assert extra not in m3.harness.store.state.reconciliation.records


async def test_a_missing_month_has_no_record_to_correct(m3: ReconciliationHarness) -> None:
    user, finding = await _finding(m3, FindingType.MISSING)

    with pytest.raises(InvalidFindingStateError):
        await m3.findings.resolve(
            user.user_id, finding.finding_id, RecordCorrection(uuid4(), amount=NET)
        )


@pytest.mark.parametrize(
    ("finding_type", "correction"),
    [
        (FindingType.DUPLICATE, {"amount": NET}),
        (FindingType.INCONSISTENT_AMOUNT, {"remove": True}),
    ],
)
async def test_the_wrong_kind_of_correction_is_refused(
    m3: ReconciliationHarness, finding_type: FindingType, correction: dict[str, object]
) -> None:
    user, finding = await _finding(m3, finding_type)

    with pytest.raises(FieldValidationError):
        await m3.findings.resolve(
            user.user_id,
            finding.finding_id,
            RecordCorrection(finding.record_ids[0], **correction),  # type: ignore[arg-type]
        )


async def test_a_record_outside_the_finding_cannot_be_corrected(
    m3: ReconciliationHarness,
) -> None:
    user, finding = await _finding(m3, FindingType.INCONSISTENT_AMOUNT)

    with pytest.raises(FieldValidationError, match="record_id"):
        await m3.findings.resolve(
            user.user_id, finding.finding_id, RecordCorrection(uuid4(), amount=NET)
        )


async def test_an_open_finding_stays_open_until_decided(m3: ReconciliationHarness) -> None:
    user, run = await m3.demo_run()

    report = await m3.queries.report(user.user_id, run.run_id)

    assert all(finding.is_open for finding in report.findings)
