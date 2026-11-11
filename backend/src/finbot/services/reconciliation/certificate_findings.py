"""TAX_FIELD_MISMATCH: documents that disagree with themselves or each other.

For a withholding certificate or an invoice, every consistency rule it
breaks that the user confirmed anyway (``document_kinds``) is reported.
For salary certificates there are two checks, on confirmed certificates only:

* an annual total that is not the sum of its twelve months, which the review
  screen warned about but the user confirmed anyway (MEDIUM);
* two confirmed certificates from one employer for one tax year that state
  different totals - at most one of them can be right (HIGH).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from decimal import Decimal
from itertools import combinations
from uuid import UUID

from finbot.domain.enums import FindingType, Severity
from finbot.domain.models.reconciliation import DiscrepancyFinding, FieldComparison
from finbot.domain.salary_certificate import tax_year_periods
from finbot.services.reconciliation import explanations
from finbot.services.reconciliation.certificate_figures import (
    FIELD_LABELS,
    TOTALS,
    CertificateFigures,
)
from finbot.services.reconciliation.document_figures import DocumentFigures
from finbot.services.reconciliation.names import folded_name

TOTAL_NOT_SUM_CONFIDENCE = 0.95
CERTIFICATES_DISAGREE_CONFIDENCE = 0.9
CONFIRMED_WARNING_CONFIDENCE = 0.95


def confirmed_warnings(
    run_id: UUID, documents: Sequence[DocumentFigures], new_id: Callable[[], UUID]
) -> list[DiscrepancyFinding]:
    """Each rule a confirmed document breaks, in a fixed order."""
    return [
        DiscrepancyFinding(
            finding_id=new_id(),
            run_id=run_id,
            finding_type=FindingType.TAX_FIELD_MISMATCH,
            severity=Severity.MEDIUM,
            confidence=CONFIRMED_WARNING_CONFIDENCE,
            description=explanations.confirmed_warning(warning.code),
            comparison=(FieldComparison(warning.field_name, warning.value, None, differs=True),),
            explained=explanations.confirmed_warning(warning.code) is not None,
            left_ref=f"{document.document_id}:{warning.field_name}",
        )
        for document in sorted(documents, key=lambda d: str(d.document_id))
        for warning in document.warnings
    ]


def tax_field_mismatches(
    run_id: UUID, certificates: Sequence[CertificateFigures], new_id: Callable[[], UUID]
) -> list[DiscrepancyFinding]:
    """Both checks over every certificate in the run, in a fixed order."""
    ordered = sorted(certificates, key=lambda c: str(c.document_id))
    found = [f for c in ordered for f in _totals_not_sums(run_id, c, new_id)]
    for first, second in combinations(ordered, 2):
        if first.tax_year == second.tax_year and folded_name(first.employer) == folded_name(
            second.employer
        ):
            found.extend(_disagreements(run_id, first, second, new_id))
    return found


def _totals_not_sums(
    run_id: UUID, certificate: CertificateFigures, new_id: Callable[[], UUID]
) -> list[DiscrepancyFinding]:
    found = []
    periods = tax_year_periods(certificate.tax_year)
    for total_field, column in TOTALS.items():
        total = certificate.totals[total_field]
        monthly = [certificate.monthly[period][column] for period in periods]
        known = [amount for amount in monthly if amount is not None]
        if total is None or len(known) != len(periods) or sum(known) == total:
            continue
        monthly_sum = sum(known, Decimal(0))
        found.append(
            DiscrepancyFinding(
                finding_id=new_id(),
                run_id=run_id,
                finding_type=FindingType.TAX_FIELD_MISMATCH,
                severity=Severity.MEDIUM,
                confidence=TOTAL_NOT_SUM_CONFIDENCE,
                description=explanations.total_not_sum(
                    FIELD_LABELS[total_field], total, monthly_sum
                ),
                comparison=(
                    FieldComparison(total_field, str(total), str(monthly_sum), differs=True),
                ),
                left_ref=f"{certificate.document_id}:{total_field}",
            )
        )
    return found


def _disagreements(
    run_id: UUID,
    first: CertificateFigures,
    second: CertificateFigures,
    new_id: Callable[[], UUID],
) -> list[DiscrepancyFinding]:
    found = []
    for total_field in TOTALS:
        a, b = first.totals[total_field], second.totals[total_field]
        if a is None or b is None or a == b:
            continue
        found.append(
            DiscrepancyFinding(
                finding_id=new_id(),
                run_id=run_id,
                finding_type=FindingType.TAX_FIELD_MISMATCH,
                severity=Severity.HIGH,
                confidence=CERTIFICATES_DISAGREE_CONFIDENCE,
                description=explanations.totals_disagree(
                    FIELD_LABELS[total_field], first.tax_year, a, b
                ),
                comparison=(FieldComparison(total_field, str(a), str(b), differs=True),),
                left_ref=f"{first.document_id}:{total_field}",
            )
        )
    return found
