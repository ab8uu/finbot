"""Findings about the records: missing, inconsistent, duplicate, unusual (FR-REC-03).

* MISSING             a certified month (or payment, or invoice) that no record pays
* INCONSISTENT_AMOUNT a month paid, but not with the certified net pay
* TAX_FIELD_MISMATCH  a record showing the document's amount before tax instead
                      of the amount after it: tax stated but not taken
* DUPLICATE           the same record (date, amount, narration, reference) twice
* UNUSUAL_PATTERN     a credit from the employer that no month accounts for, or
                      a paired credit that is a robust outlier among the employer's

Each finding carries a confidence (FR-REC-04), the compared values side by
side and, where the facts allow, a templated explanation (FR-REC-05).
"""

from __future__ import annotations

import statistics
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from finbot.domain.enums import DocumentType, FindingType, Severity
from finbot.domain.models.reconciliation import DiscrepancyFinding, FieldComparison, Thresholds
from finbot.services.reconciliation import explanations
from finbot.services.reconciliation.matching import CandidateRecord, ExpectedEntry, MethodScore
from finbot.services.reconciliation.names import identity_key, name_similarity
from finbot.services.reconciliation.scorer import Assignment, PairKey

NO_CANDIDATE_CONFIDENCE = 0.95
MIN_FINDING_CONFIDENCE = 0.5
DUPLICATE_SAME_REFERENCE_CONFIDENCE = 0.95
DUPLICATE_CONFIDENCE = 0.85
HIGH_DIFFERENCE = Decimal("0.10")
MEDIUM_DIFFERENCE = Decimal("0.01")
# Robust z-score (median and MAD) above which a credit is an outlier (Iglewicz and Hoaglin).
OUTLIER_Z = 3.5
_MAD_SCALE = 0.6745
OUTLIER_CONFIDENCE = 0.7


@dataclass(frozen=True, slots=True)
class RecordEvidence:
    """Everything the record findings are decided from, for one run."""

    run_id: UUID
    entries: Sequence[ExpectedEntry]
    records: Sequence[CandidateRecord]
    best: Mapping[PairKey, MethodScore]
    assignments: Sequence[Assignment]
    thresholds: Thresholds
    new_id: Callable[[], UUID]

    def finding(
        self,
        finding_type: FindingType,
        severity: Severity,
        confidence: float,
        description: str | None,
        comparison: tuple[FieldComparison, ...],
        *,
        left_ref: str | None = None,
        record_ids: tuple[UUID, ...] = (),
        method: MethodScore | None = None,
    ) -> DiscrepancyFinding:
        """A new open finding of this run; unexplained when there is no description.

        ``method`` is the score that paired (or most nearly paired) the records.
        """
        return DiscrepancyFinding(
            finding_id=self.new_id(),
            run_id=self.run_id,
            finding_type=finding_type,
            severity=severity,
            confidence=round(confidence, 4),
            description=description,
            comparison=comparison,
            explained=description is not None,
            left_ref=left_ref,
            record_ids=record_ids,
            match_method=method.method if method is not None else None,
            match_score=method.score if method is not None else None,
        )


def missing(evidence: RecordEvidence) -> list[DiscrepancyFinding]:
    """Months with a certified amount that no record was paired with."""
    paid = {assignment.entry.ref for assignment in evidence.assignments}
    found = []
    for entry in sorted(evidence.entries, key=lambda e: e.ref):
        if entry.ref in paid or entry.expected_amount == 0:
            continue
        closest = min(
            (score for key, score in evidence.best.items() if key[0] == entry.ref),
            key=lambda s: (s.rank, str(s.record_id)),
            default=None,
        )
        confidence = (
            NO_CANDIDATE_CONFIDENCE
            if closest is None
            else max(MIN_FINDING_CONFIDENCE, 1.0 - closest.score)
        )
        expected = entry.expected_amount
        found.append(
            evidence.finding(
                FindingType.MISSING,
                Severity.HIGH,
                confidence,
                explanations.missing(entry.period, expected, entry.window),
                (
                    FieldComparison("period", entry.period, None, differs=True),
                    FieldComparison("amount", _text(expected), None, differs=True),
                ),
                left_ref=entry.ref,
                record_ids=(closest.record_id,) if closest is not None else (),
                method=closest,
            )
        )
    return found


def inconsistent_amounts(evidence: RecordEvidence) -> list[DiscrepancyFinding]:
    """Paired entries whose record differs from the certified amount."""
    found = []
    for assignment in evidence.assignments:
        expected, record = assignment.entry.expected_amount, assignment.record
        size = abs(record.amount)
        if expected is None or size == expected:
            continue
        alternate = _alternate_shown(assignment)
        if alternate is not None:
            found.append(_alternate_finding(evidence, assignment, expected, alternate))
            continue
        relative = abs(size - expected) / expected if expected else Decimal(1)
        best = assignment.best
        found.append(
            evidence.finding(
                FindingType.INCONSISTENT_AMOUNT,
                severity_for(relative),
                best.score,
                explanations.inconsistent_amount(
                    assignment.entry.period,
                    expected,
                    record.amount,
                    record.record_date,
                    method=best.method,
                    score=best.score,
                ),
                (
                    FieldComparison("amount", str(expected), str(size), differs=True),
                    FieldComparison(
                        "period",
                        assignment.entry.period,
                        record.record_date.isoformat(),
                        differs=False,
                    ),
                ),
                left_ref=assignment.entry.ref,
                record_ids=(record.record_id,),
                method=best,
            )
        )
    return found


def _alternate_shown(assignment: Assignment) -> tuple[str, Decimal] | None:
    """The document's other amount that the record shows exactly, if any."""
    size = abs(assignment.record.amount)
    return next(
        ((name, amount) for name, amount in assignment.entry.alternates.items() if amount == size),
        None,
    )


def _alternate_finding(
    evidence: RecordEvidence,
    assignment: Assignment,
    expected: Decimal,
    alternate: tuple[str, Decimal],
) -> DiscrepancyFinding:
    entry, record, best = assignment.entry, assignment.record, assignment.best
    name, amount = alternate
    return evidence.finding(
        FindingType.TAX_FIELD_MISMATCH,
        Severity.HIGH,
        best.score,
        explanations.alternate_paid(
            entry.period, name, amount, expected, paid=record.amount, paid_on=record.record_date
        ),
        (
            FieldComparison("amount", str(expected), str(abs(record.amount)), differs=True),
            FieldComparison(name, str(amount), str(abs(record.amount)), differs=False),
            FieldComparison("period", entry.period, record.record_date.isoformat(), differs=False),
        ),
        left_ref=entry.ref,
        record_ids=(record.record_id,),
        method=best,
    )


def duplicates(evidence: RecordEvidence) -> tuple[list[DiscrepancyFinding], set[UUID]]:
    """Records repeated exactly; also returns the extra copies, which pay nothing."""
    by_record = {a.record.record_id: a for a in evidence.assignments}
    groups: dict[tuple[object, ...], list[CandidateRecord]] = {}
    for record in sorted(evidence.records, key=lambda r: r.sort_key):
        groups.setdefault(_duplicate_key(record), []).append(record)
    found: list[DiscrepancyFinding] = []
    extras: set[UUID] = set()
    for group in (g for g in groups.values() if len(g) > 1):
        kept = next((r for r in group if r.record_id in by_record), group[0])
        copies = [kept, *(r for r in group if r is not kept)]
        extras.update(r.record_id for r in copies[1:])
        paired = by_record.get(kept.record_id)
        expected = paired.entry.expected_amount if paired is not None else None
        same_reference = bool(kept.reference)
        found.append(
            evidence.finding(
                FindingType.DUPLICATE,
                Severity.MEDIUM,
                DUPLICATE_SAME_REFERENCE_CONFIDENCE if same_reference else DUPLICATE_CONFIDENCE,
                explanations.duplicate(kept.amount, kept.record_date, len(copies), same_reference),
                (
                    FieldComparison("copies", "1", str(len(copies)), differs=True),
                    FieldComparison("amount", _text(expected), str(kept.amount), differs=False),
                ),
                left_ref=paired.entry.ref if paired is not None else None,
                record_ids=tuple(r.record_id for r in copies),
                method=paired.best if paired is not None else None,
            )
        )
    return found, extras


def unusual_patterns(
    evidence: RecordEvidence, explained_elsewhere: set[UUID]
) -> list[DiscrepancyFinding]:
    """Employer credits no month accounts for, and paired credits far from the usual."""
    accounted = {a.record.record_id for a in evidence.assignments} | explained_elsewhere
    employers = sorted(
        {e.party for e in evidence.entries if e.party and e.kind is DocumentType.SALARY_CERTIFICATE}
    )
    span = _tax_year_span(evidence.entries)
    found = []
    for record in sorted(evidence.records, key=lambda r: r.sort_key):
        if record.amount <= 0 or record.record_id in accounted:
            continue
        if span is None or not span[0] <= record.record_date <= span[1]:
            continue
        similarity = max((_payer_similarity(e, record) for e in employers), default=0.0)
        if similarity >= evidence.thresholds.match_threshold:
            found.append(
                evidence.finding(
                    FindingType.UNUSUAL_PATTERN,
                    Severity.MEDIUM,
                    similarity,
                    explanations.unlisted_credit(record.amount, record.record_date),
                    (FieldComparison("amount", None, str(record.amount), differs=True),),
                    record_ids=(record.record_id,),
                )
            )
    return found + _outliers(evidence, explained_elsewhere)


def _outliers(evidence: RecordEvidence, explained_elsewhere: set[UUID]) -> list[DiscrepancyFinding]:
    found = []
    by_document: dict[UUID, list[Assignment]] = {}
    for assignment in evidence.assignments:
        by_document.setdefault(assignment.entry.document_id, []).append(assignment)
    for assignments in by_document.values():
        amounts = [a.record.amount for a in assignments]
        median = statistics.median(amounts)
        spread = statistics.median(abs(amount - median) for amount in amounts)
        if spread == 0:
            continue
        for assignment in assignments:
            record = assignment.record
            z = _MAD_SCALE * float(abs(record.amount - median) / spread)
            if z <= OUTLIER_Z or record.record_id in explained_elsewhere:
                continue
            found.append(
                evidence.finding(
                    FindingType.UNUSUAL_PATTERN,
                    Severity.LOW,
                    OUTLIER_CONFIDENCE,
                    explanations.unusual_amount(record.amount, record.record_date, median),
                    (FieldComparison("amount", str(median), str(record.amount), differs=True),),
                    left_ref=assignment.entry.ref,
                    record_ids=(record.record_id,),
                    method=assignment.best,
                )
            )
    return found


def severity_for(relative: Decimal) -> Severity:
    """How much a relative amount difference matters."""
    if relative >= HIGH_DIFFERENCE:
        return Severity.HIGH
    if relative >= MEDIUM_DIFFERENCE:
        return Severity.MEDIUM
    return Severity.LOW


def _duplicate_key(record: CandidateRecord) -> tuple[object, ...]:
    return (
        record.record_date,
        record.amount,
        identity_key(record.description),
        identity_key(record.reference or ""),
    )


def _payer_similarity(employer: str, record: CandidateRecord) -> float:
    similarity = name_similarity(employer, record.description)
    if record.counterparty:
        similarity = max(similarity, name_similarity(employer, record.counterparty))
    return similarity


def _tax_year_span(entries: Sequence[ExpectedEntry]) -> tuple[date, date] | None:
    windows = [entry.window for entry in entries]
    if not windows:
        return None
    return min(w[0] for w in windows), max(w[1] for w in windows)


def _text(amount: Decimal | None) -> str | None:
    return str(amount) if amount is not None else None
