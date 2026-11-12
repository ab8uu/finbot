"""FR-REC-01: withholding certificates and invoices reconciled with records from several sources."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

from finbot.domain.enums import DocumentType, FindingType
from finbot.domain.models.reconciliation import Thresholds
from finbot.services.reconciliation.alignment import align_sources
from finbot.services.reconciliation.certificate_figures import CertificateFigures
from finbot.services.reconciliation.discrepancy_classifier import ReconciliationResult, reconcile
from finbot.services.reconciliation.document_figures import DocumentFigures, document_figures
from finbot.services.reconciliation.exact_matcher import exact_scores
from finbot.services.reconciliation.fuzzy_matcher import fuzzy_scores
from finbot.services.reconciliation.matching import CandidateRecord, candidate_pairs
from tests.unit.services.reconciliation.builders import IMPORT_ID, certificate, record

RUN_ID = UUID("00000000-0000-4000-8000-00000000aaaa")
AGENT = "Indus Freight Services (Private) Limited"
SELLER = "Ravi Office Supplies"
OTHER_IMPORT = UUID("00000000-0000-4000-8000-000000000002")


def _withholding(**overrides: str) -> DocumentFigures:
    values = {
        "withholding_agent_name": AGENT,
        "tax_year": "2026",
        "payment_date": "2025-12-15",
        "gross_amount": "480000.00",
        "tax_deducted": "28800.00",
        **overrides,
    }
    return document_figures(DocumentType.WITHHOLDING_CERTIFICATE, uuid4(), 2026, _read(values))


def _invoice(**overrides: str) -> DocumentFigures:
    values = {
        "seller_name": SELLER,
        "invoice_number": "ROS-2026-0193",
        "invoice_date": "2026-03-04",
        "total_excl_tax": "59900.00",
        "total_sales_tax": "10782.00",
        "total_amount": "70682.00",
        **overrides,
    }
    return document_figures(DocumentType.INVOICE, uuid4(), 2026, _read(values))


def _read(values: dict[str, str]) -> dict[str, str]:
    """An empty override means the field was not read: it is absent, as in a real document."""
    return {name: value for name, value in values.items() if value}


def _paid(on: date, amount: str, narration: str, import_id: UUID = IMPORT_ID) -> CandidateRecord:
    return CandidateRecord(uuid4(), import_id, 2, on, Decimal(amount), narration, None, None)


def _run(
    documents: Sequence[CertificateFigures | DocumentFigures], records: Sequence[CandidateRecord]
) -> ReconciliationResult:
    entries = [entry for document in documents for entry in document.entries()]
    pairs = candidate_pairs(entries, records)
    return reconcile(
        RUN_ID,
        documents=documents,
        records=records,
        pairs=pairs,
        matcher_outputs=[exact_scores(pairs, 0.1), fuzzy_scores(pairs, 0.1)],
        thresholds=Thresholds(),
    )


def _types(result: ReconciliationResult) -> list[FindingType]:
    return [finding.finding_type for finding in result.findings]


# --- What each document expects ------------------------------------------------------------


def test_a_withholding_certificate_expects_the_payment_after_tax_around_its_date() -> None:
    (entry,) = _withholding().entries()

    assert (entry.expected_amount, entry.party, entry.period) == (
        Decimal("451200.00"),
        AGENT,
        "payment 2025-12-15",
    )
    assert entry.window == (date(2025, 12, 5), date(2026, 1, 4))
    assert entry.alternates == {"gross_amount": Decimal("480000.00")}


def test_without_a_payment_date_the_whole_tax_year_is_searched() -> None:
    (entry,) = _withholding(payment_date="").entries()

    assert entry.window == (date(2025, 7, 1), date(2026, 6, 30))


def test_an_invoice_expects_its_total_paid_either_way() -> None:
    (entry,) = _invoice().entries()
    pairs = candidate_pairs(
        [entry],
        [
            _paid(date(2026, 3, 20), "-70682.00", "IBFT RAVI OFFICE SUPPLIES"),
            _paid(date(2026, 3, 21), "70682.00", "RAVI OFFICE SUPPLIES"),
            _paid(date(2026, 8, 1), "-70682.00", "RAVI OFFICE SUPPLIES"),  # too late
        ],
    )

    assert len(pairs) == 2


def test_a_document_without_its_amount_expects_nothing() -> None:
    assert _invoice(total_amount="").entries() == ()


# --- Findings ------------------------------------------------------------------------------


def test_a_withholding_payment_after_tax_matches_with_no_finding() -> None:
    result = _run([_withholding()], [_paid(date(2025, 12, 16), "451200.00", f"IBFT {AGENT}")])

    assert (result.matched_count, _types(result)) == (1, [])


def test_the_full_gross_paid_means_the_tax_may_not_have_been_withheld() -> None:
    result = _run([_withholding()], [_paid(date(2025, 12, 16), "480000.00", f"IBFT {AGENT}")])

    (finding,) = result.findings
    assert finding.finding_type is FindingType.TAX_FIELD_MISMATCH
    assert finding.description is not None
    assert "gross amount before tax" in finding.description
    assert "Rs 480,000.00" in finding.description


def test_an_invoice_paid_without_its_sales_tax_is_a_tax_field_mismatch() -> None:
    result = _run([_invoice()], [_paid(date(2026, 3, 20), "-59900.00", f"IBFT {SELLER}")])

    (finding,) = result.findings
    assert finding.finding_type is FindingType.TAX_FIELD_MISMATCH
    assert finding.description is not None
    assert "value before sales tax" in finding.description


def test_an_unpaid_invoice_is_missing_in_the_invoices_own_words() -> None:
    result = _run([_invoice()], [])

    (finding,) = result.findings
    assert finding.finding_type is FindingType.MISSING
    assert finding.description is not None
    assert "the invoice lists a total of Rs 70,682.00 for invoice ROS-2026-0193" in (
        finding.description
    )


def test_an_invoice_paid_short_is_an_inconsistent_amount() -> None:
    result = _run([_invoice()], [_paid(date(2026, 3, 20), "-68000.00", f"IBFT {SELLER}")])

    (finding,) = result.findings
    assert finding.finding_type is FindingType.INCONSISTENT_AMOUNT
    assert finding.description is not None
    assert "the payment of Rs 68,000.00" in finding.description


def test_a_rule_confirmed_despite_its_warning_is_reported() -> None:
    result = _run(
        [_invoice(total_amount="71000.00")],
        [_paid(date(2026, 3, 20), "-71000.00", f"IBFT {SELLER}")],
    )

    (finding,) = result.findings
    assert (finding.finding_type, finding.left_ref is not None) == (
        FindingType.TAX_FIELD_MISMATCH,
        True,
    )
    assert finding.description is not None
    assert "plus sales tax is not its total" in finding.description


def test_salary_withholding_and_invoice_reconcile_together() -> None:
    records = [
        record(on=date(2025, 7, 28)),
        _paid(date(2025, 12, 16), "451200.00", f"IBFT {AGENT}"),
        _paid(date(2026, 3, 20), "-70682.00", f"IBFT {SELLER}"),
    ]
    salary = certificate(nets=dict.fromkeys(_months_after_july(), "0"))

    result = _run([salary, _withholding(), _invoice()], records)

    assert (result.entry_count, result.matched_count, _types(result)) == (14, 3, [])


# --- Aligning sources ----------------------------------------------------------------------


def test_the_same_transaction_in_two_imports_is_compared_once() -> None:
    bank_csv = _paid(date(2025, 12, 16), "451200.00", f"IBFT {AGENT}")
    scanned = _paid(date(2025, 12, 16), "451200.00", f"ibft {AGENT}", OTHER_IMPORT)

    aligned = align_sources([bank_csv, scanned])

    assert (len(aligned.records), aligned.aligned_count) == (1, 1)
    assert _types(_run([_withholding()], aligned.records)) == []


def test_a_repeat_inside_one_import_is_still_a_duplicate() -> None:
    first = _paid(date(2025, 12, 16), "451200.00", f"IBFT {AGENT}")
    again = _paid(date(2025, 12, 16), "451200.00", f"IBFT {AGENT}")
    other_source = _paid(date(2025, 12, 16), "451200.00", f"IBFT {AGENT}", OTHER_IMPORT)

    aligned = align_sources([first, again, other_source])

    assert (len(aligned.records), aligned.aligned_count) == (2, 1)
    assert FindingType.DUPLICATE in _types(_run([_withholding()], aligned.records))


def _months_after_july() -> list[str]:
    return [f"2025-{m:02d}" for m in range(8, 13)] + [f"2026-{m:02d}" for m in range(1, 7)]
