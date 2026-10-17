"""UC-08 steps 7-9: pair months with records, then classify and explain what differs.

``reconcile`` is the single entry point after the matchers have run. Its
inputs are plain values and its output depends only on them - not on which
matcher finished first, nor on the order records were read - so a run can
be repeated and give the same report.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from uuid import UUID, uuid4

from finbot.domain.models.reconciliation import DiscrepancyFinding, MatchResult, Thresholds
from finbot.services.reconciliation.certificate_figures import CertificateFigures
from finbot.services.reconciliation.certificate_findings import tax_field_mismatches
from finbot.services.reconciliation.matching import CandidatePair, CandidateRecord, MethodScore
from finbot.services.reconciliation.record_findings import (
    RecordEvidence,
    duplicates,
    inconsistent_amounts,
    missing,
    unusual_patterns,
)
from finbot.services.reconciliation.scorer import assign, best_per_pair, match_results, merge


@dataclass(frozen=True, slots=True)
class ReconciliationResult:
    """What a run stores: every compared pair and every finding, with the run's counts."""

    matches: tuple[MatchResult, ...]
    findings: tuple[DiscrepancyFinding, ...]
    entry_count: int
    matched_count: int


def reconcile(
    run_id: UUID,
    *,
    certificates: Sequence[CertificateFigures],
    records: Sequence[CandidateRecord],
    pairs: Sequence[CandidatePair],
    matcher_outputs: Iterable[Sequence[MethodScore]],
    thresholds: Thresholds,
    new_id: Callable[[], UUID] = uuid4,
) -> ReconciliationResult:
    """Merge the matchers' scores, pair, and classify every discrepancy."""
    scores = merge(matcher_outputs)
    best = best_per_pair(scores)
    assignments = assign(pairs, best, thresholds)
    entries = [entry for certificate in certificates for entry in certificate.entries()]
    evidence = RecordEvidence(run_id, entries, records, best, assignments, thresholds, new_id)
    amounts = inconsistent_amounts(evidence)
    copies, extra_copies = duplicates(evidence)
    flagged = {record_id for finding in amounts for record_id in finding.record_ids}
    findings = [
        *tax_field_mismatches(run_id, certificates, new_id),
        *missing(evidence),
        *amounts,
        *copies,
        *unusual_patterns(evidence, explained_elsewhere=extra_copies | flagged),
    ]
    return ReconciliationResult(
        matches=match_results(run_id, scores, assignments, thresholds, new_id),
        findings=tuple(findings),
        entry_count=len(entries),
        matched_count=len(assignments),
    )
