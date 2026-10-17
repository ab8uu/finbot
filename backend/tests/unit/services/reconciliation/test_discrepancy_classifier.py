"""UC-08 steps 8-9 and A1.8: classifying, scoring and explaining every kind of finding."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from uuid import UUID

import pytest

from finbot.domain.enums import FindingType, MatchMethod, Severity
from finbot.domain.models.reconciliation import Thresholds
from finbot.services.reconciliation.certificate_figures import CertificateFigures
from finbot.services.reconciliation.discrepancy_classifier import ReconciliationResult, reconcile
from finbot.services.reconciliation.exact_matcher import exact_scores
from finbot.services.reconciliation.fuzzy_matcher import fuzzy_scores
from finbot.services.reconciliation.matching import CandidateRecord, candidate_pairs
from tests.unit.services.reconciliation.builders import (
    NET,
    certificate,
    demo_certificate,
    demo_records,
    record,
)

RUN_ID = UUID("00000000-0000-4000-8000-0000000000aa")
SECOND_DOCUMENT = UUID("00000000-0000-4000-8000-0000000000d1")


def _salaries(
    skip: Sequence[str] = (), amounts: dict[str, Decimal] | None = None
) -> list[CandidateRecord]:
    """One salary credit on the 28th of every month of TY2026, of NET unless ``amounts`` says."""
    months = [(2025, month) for month in range(7, 13)] + [(2026, month) for month in range(1, 7)]
    return [
        record(
            on=date(year, month, 28),
            amount=(amounts or {}).get(f"{year}-{month:02d}", NET),
            row_number=index + 2,
            reference=f"SAL-{year}-{month}",
        )
        for index, (year, month) in enumerate(months)
        if f"{year}-{month:02d}" not in skip
    ]


def _run(
    records: Sequence[CandidateRecord], certificates: Sequence[CertificateFigures] | None = None
) -> ReconciliationResult:
    figures = list(certificates) if certificates is not None else [certificate()]
    entries = [entry for figure in figures for entry in figure.entries()]
    pairs = candidate_pairs(entries, records)
    return reconcile(
        RUN_ID,
        certificates=figures,
        records=records,
        pairs=pairs,
        matcher_outputs=[exact_scores(pairs, 0.1), fuzzy_scores(pairs, 0.1)],
        thresholds=Thresholds(),
    )


def _types(result: ReconciliationResult) -> list[FindingType]:
    return [finding.finding_type for finding in result.findings]


def test_the_demo_statement_produces_exactly_the_three_planted_findings() -> None:
    result = _run(demo_records(), [demo_certificate()])

    assert sorted((f.finding_type, str(f.left_ref).split(":")[1]) for f in result.findings) == [
        (FindingType.DUPLICATE, "2026-01"),
        (FindingType.INCONSISTENT_AMOUNT, "2026-03"),
        (FindingType.MISSING, "2025-11"),
    ]


def test_the_demo_name_variation_is_matched_by_fuzzy_matching_alone() -> None:
    result = _run(demo_records(), [demo_certificate()])

    assert (result.matched_count, result.entry_count) == (11, 12)
    assert {m.method for m in result.matches} == {MatchMethod.FUZZY}


def test_a_statement_that_agrees_has_no_findings() -> None:
    result = _run(_salaries())

    assert (result.findings, result.matched_count) == ((), 12)


def test_a_month_with_no_credit_is_missing() -> None:
    result = _run(_salaries(skip=["2025-11"]))

    (finding,) = result.findings
    assert (finding.finding_type, finding.severity, finding.confidence) == (
        FindingType.MISSING,
        Severity.HIGH,
        0.95,
    )


def test_a_missing_month_without_a_certified_amount_is_unexplained() -> None:
    figures = certificate(nets={"2025-11": None})

    (finding,) = _run(_salaries(skip=["2025-11"]), [figures]).findings

    assert (finding.explained, finding.description, len(finding.comparison)) == (False, None, 2)


def test_a_month_certified_as_zero_expects_no_credit() -> None:
    figures = certificate(nets={"2025-11": "0.00"})

    assert _run(_salaries(skip=["2025-11"]), [figures]).findings == ()


@pytest.mark.parametrize(
    ("credited", "severity"),
    [
        (NET - Decimal(10000), Severity.MEDIUM),
        (NET - Decimal(500), Severity.LOW),
        (NET * Decimal("0.85"), Severity.HIGH),
    ],
)
def test_a_wrong_amount_is_inconsistent_with_a_severity_by_size(
    credited: Decimal, severity: Severity
) -> None:
    records = _salaries(amounts={"2026-03": credited})

    (finding,) = _run(records).findings

    assert (finding.finding_type, finding.severity) == (FindingType.INCONSISTENT_AMOUNT, severity)


def test_an_inconsistent_amount_explains_the_difference_and_the_pairing() -> None:
    records = _salaries(amounts={"2026-03": NET - Decimal(10000)})

    (finding,) = _run(records).findings

    assert finding.description is not None
    assert "Rs 10,000.00 less than the certified net pay of Rs 261,166.00" in finding.description
    assert "fuzzy name matching" in finding.description


def test_a_repeated_credit_is_a_duplicate_listing_every_copy() -> None:
    records = _salaries()
    copy = record(on=records[0].record_date, reference=records[0].reference, row_number=99)

    (finding,) = _run([*records, copy]).findings

    assert (finding.finding_type, finding.record_ids) == (
        FindingType.DUPLICATE,
        (records[0].record_id, copy.record_id),
    )


def test_a_duplicate_without_a_reference_is_less_certain() -> None:
    records = [*_salaries(skip=["2025-07"]), record(), record(row_number=3)]

    (finding,) = _run(records).findings

    assert finding.confidence == 0.85


def test_an_extra_credit_from_the_employer_is_an_unusual_pattern() -> None:
    bonus = record(on=date(2025, 12, 20), amount=Decimal("50000.00"), row_number=50)

    (finding,) = _run([*_salaries(), bonus]).findings

    assert (finding.finding_type, finding.record_ids) == (
        FindingType.UNUSUAL_PATTERN,
        (bonus.record_id,),
    )


def test_a_credit_far_from_the_usual_amount_is_an_outlier_even_when_certified() -> None:
    raised = {period: Decimal("262166.00") for period in ("2026-01", "2026-02", "2026-03")}
    raised |= {period: Decimal("262166.00") for period in ("2026-04", "2026-05")}
    raised["2026-06"] = Decimal("900000.00")
    figures = certificate(nets={period: str(amount) for period, amount in raised.items()})

    (finding,) = _run(_salaries(amounts=raised), [figures]).findings

    assert (finding.finding_type, finding.severity) == (FindingType.UNUSUAL_PATTERN, Severity.LOW)


def test_a_total_that_is_not_the_sum_of_its_months_is_a_tax_field_mismatch() -> None:
    figures = certificate(totals={"total_net_paid": "3134000.00"})

    (finding,) = _run(_salaries(), [figures]).findings

    assert (finding.finding_type, finding.severity, finding.comparison[0].record_value) == (
        FindingType.TAX_FIELD_MISMATCH,
        Severity.MEDIUM,
        str(NET * 12),
    )


def test_two_certificates_that_disagree_are_a_high_tax_field_mismatch() -> None:
    first = certificate(totals={"total_tax_deducted": "466000.00"})
    second = certificate(totals={"total_tax_deducted": "466500.00"}, document_id=SECOND_DOCUMENT)

    findings = [
        f
        for f in _run(_salaries(), [first, second]).findings
        if f.finding_type is FindingType.TAX_FIELD_MISMATCH
    ]

    assert [(f.severity, f.comparison[0].field) for f in findings] == [
        (Severity.HIGH, "total_tax_deducted")
    ]


def test_certificates_from_different_employers_are_not_compared() -> None:
    first = certificate(totals={"total_tax_deducted": "466000.00"})
    second = certificate(
        totals={"total_tax_deducted": "1.00"}, document_id=SECOND_DOCUMENT, employer="Other Ltd"
    )

    types = _types(_run(_salaries(), [first, second]))

    assert FindingType.TAX_FIELD_MISMATCH not in types


def test_every_finding_has_a_confidence_between_zero_and_one() -> None:
    result = _run(demo_records(), [demo_certificate()])

    assert all(0 <= finding.confidence <= 1 for finding in result.findings)
