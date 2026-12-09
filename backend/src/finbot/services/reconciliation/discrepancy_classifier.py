from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from uuid import UUID, uuid4

from finbot.domain.models.reconciliation import DiscrepancyFinding, MatchResult, Thresholds
from finbot.services.reconciliation.certificate_figures import CertificateFigures
from finbot.services.reconciliation.certificate_findings import (
    confirmed_warnings,
    tax_field_mismatches,
)
from finbot.services.reconciliation.document_figures import DocumentFigures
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
    matches: tuple[MatchResult, ...]
    findings: tuple[DiscrepancyFinding, ...]
    entry_count: int
    matched_count: int


def reconcile(
    run_id: UUID,
    *,
    documents: Sequence[CertificateFigures | DocumentFigures],
    records: Sequence[CandidateRecord],
    pairs: Sequence[CandidatePair],
    matcher_outputs: Iterable[Sequence[MethodScore]],
    thresholds: Thresholds,
    new_id: Callable[[], UUID] = uuid4,
) -> ReconciliationResult:
    scores = merge(matcher_outputs)
    best = best_per_pair(scores)
    assignments = assign(pairs, best, thresholds)
    entries = [entry for document in documents for entry in document.entries()]
    certificates = [d for d in documents if isinstance(d, CertificateFigures)]
    others = [d for d in documents if isinstance(d, DocumentFigures)]
    evidence = RecordEvidence(run_id, entries, records, best, assignments, thresholds, new_id)
    amounts = inconsistent_amounts(evidence)
    copies, extra_copies = duplicates(evidence)
    flagged = {record_id for finding in amounts for record_id in finding.record_ids}
    findings = [
        *tax_field_mismatches(run_id, certificates, new_id),
        *confirmed_warnings(run_id, others, new_id),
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
