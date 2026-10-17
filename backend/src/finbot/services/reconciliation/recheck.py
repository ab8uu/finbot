"""Re-checking one finding after the user corrects its record (UC-09 step 5, A2.5).

Only the affected finding is re-checked, never the whole run: the amount is
compared again with the certified figure stored on the finding, or the
remaining copies of a duplicate are counted again. If the difference is gone
the finding is RESOLVED; otherwise it stays open with the new evidence.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from decimal import Decimal

from finbot.domain.enums import FindingType
from finbot.domain.models.reconciliation import DiscrepancyFinding, FieldComparison
from finbot.services.reconciliation import explanations
from finbot.services.reconciliation.matching import CandidateRecord
from finbot.services.reconciliation.record_findings import severity_for

AMOUNT_FIELD = "amount"
PERIOD_FIELD = "period"


@dataclass(frozen=True, slots=True)
class RecheckOutcome:
    """Either the difference is gone, or the finding as it now stands."""

    resolved: bool
    recheck: DiscrepancyFinding | None = None


def recheck(finding: DiscrepancyFinding, records: Sequence[CandidateRecord]) -> RecheckOutcome:
    """``records`` are the finding's records that still exist, as they are now."""
    if finding.finding_type is FindingType.DUPLICATE:
        return _duplicate(finding, records)
    if finding.finding_type is FindingType.INCONSISTENT_AMOUNT:
        return _amount(finding, records)
    raise ValueError(f"{finding.finding_type} cannot be resolved by correcting a record")


def _amount(finding: DiscrepancyFinding, records: Sequence[CandidateRecord]) -> RecheckOutcome:
    expected_text = _document_value(finding, AMOUNT_FIELD)
    period = _document_value(finding, PERIOD_FIELD)
    if not records or expected_text is None or period is None:
        return RecheckOutcome(resolved=False, recheck=replace(finding, explained=False))
    record, expected = records[0], Decimal(expected_text)
    if record.amount == expected:
        return RecheckOutcome(resolved=True)
    description = None
    if finding.match_method is not None and finding.match_score is not None:
        description = explanations.inconsistent_amount(
            period,
            expected,
            record.amount,
            record.record_date,
            method=finding.match_method,
            score=finding.match_score,
        )
    return RecheckOutcome(
        resolved=False,
        recheck=replace(
            finding,
            severity=severity_for(abs(record.amount - expected) / expected),
            description=description,
            explained=description is not None,
            comparison=(
                FieldComparison(AMOUNT_FIELD, expected_text, str(record.amount), differs=True),
                FieldComparison(
                    PERIOD_FIELD, period, record.record_date.isoformat(), differs=False
                ),
            ),
        ),
    )


def _duplicate(finding: DiscrepancyFinding, records: Sequence[CandidateRecord]) -> RecheckOutcome:
    if len(records) <= 1:
        return RecheckOutcome(resolved=True)
    kept = records[0]
    return RecheckOutcome(
        resolved=False,
        recheck=replace(
            finding,
            record_ids=tuple(record.record_id for record in records),
            description=explanations.duplicate(
                kept.amount, kept.record_date, len(records), bool(kept.reference)
            ),
            explained=True,
            comparison=(
                FieldComparison("copies", "1", str(len(records)), differs=True),
                *(row for row in finding.comparison if row.field == AMOUNT_FIELD),
            ),
        ),
    )


def _document_value(finding: DiscrepancyFinding, field: str) -> str | None:
    return next((row.document_value for row in finding.comparison if row.field == field), None)
