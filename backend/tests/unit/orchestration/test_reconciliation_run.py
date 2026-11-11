"""UC-08 steps 4-10, A1.8, A2.11, E2.6 and E3.4, through the real graph and runner."""

from __future__ import annotations

import pytest

from finbot.domain.enums import AuditAction, DocumentType, FindingType, JobStatus, RunStatus
from finbot.domain.models.reconciliation import Thresholds
from finbot.interfaces.pii_masker import MaskedText, PiiMaskingError
from finbot.orchestration.job_records import RunOutcome
from finbot.orchestration.nodes.reconciliation import match
from tests.fakes.harness import Harness
from tests.fakes.reconciliation import ReconciliationHarness

MONTHS = [(2025, month) for month in range(7, 13)] + [(2026, month) for month in range(1, 7)]
# The demo certificate certifies 261,166.00 a month, and 261,174.00 in June.
AGREEING_STATEMENT = b"Date,Narration,Amount\n" + b"".join(
    f"28/{month:02d}/{year},SALARY ZARNAB TEXTILE MILLS PVT LTD,"
    f"{'261174.00' if (year, month) == (2026, 6) else '261166.00'}\n".encode()
    for year, month in MONTHS
)
IDENTIFIERS = ("03520-7718492-5", "PK00ZZZB0000001234567890", "0300-1234567", "areeb@example.test")
WITH_IDENTIFIERS = (
    "Date,Narration,Amount\n"
    f"28/07/2025,SALARY ZARNAB CNIC {IDENTIFIERS[0]},261166.00\n"
    f"28/08/2025,SALARY ZARNAB IBAN {IDENTIFIERS[1]},261166.00\n"
    f"28/09/2025,تنخواہ زرناب فون {IDENTIFIERS[2]},261166.00\n"
    f"28/10/2025,tankhwah zarnab email {IDENTIFIERS[3]},261166.00\n"
).encode()


class FailingMasker:
    def mask(self, text: str) -> MaskedText:
        raise PiiMaskingError("model failed")


async def test_the_demo_run_completes_with_its_three_findings(m3: ReconciliationHarness) -> None:
    _, run = await m3.demo_run()

    findings = m3.harness.store.state.reconciliation.findings.values()
    assert (run.status, run.finding_count, run.matched_count, run.entry_count) == (
        RunStatus.COMPLETED,
        3,
        11,
        12,
    )
    assert {f.finding_type for f in findings} == {
        FindingType.MISSING,
        FindingType.INCONSISTENT_AMOUNT,
        FindingType.DUPLICATE,
    }


async def test_every_compared_pair_is_stored_with_the_winners_marked(
    m3: ReconciliationHarness,
) -> None:
    _, run = await m3.demo_run()

    matches = m3.harness.store.state.reconciliation.matches[run.run_id]
    assert (sum(m.selected for m in matches), {m.method.value for m in matches}) == (
        11,
        {"FUZZY", "SEMANTIC"},
    )


async def test_a_run_is_audited_from_request_to_completion(m3: ReconciliationHarness) -> None:
    await m3.demo_run()

    actions = [entry.action for entry in m3.harness.store.state.audit]
    assert actions[-3:] == [
        AuditAction.RECONCILIATION_REQUESTED,
        AuditAction.RECONCILIATION_STARTED,
        AuditAction.RECONCILIATION_COMPLETED,
    ]


async def test_records_that_all_agree_produce_no_findings(m3: ReconciliationHarness) -> None:
    user = await m3.user()
    document_id = await m3.confirmed_certificate(user)
    imported = await m3.imported(user, AGREEING_STATEMENT)

    run = await m3.reconciled(user, [document_id], [imported.import_id])

    assert (run.status, run.finding_count, run.matched_count) == (RunStatus.COMPLETED, 0, 12)


async def test_without_the_embedding_service_the_run_says_so(m3: ReconciliationHarness) -> None:
    m3.embeddings.unavailable = True

    _, run = await m3.demo_run()

    assert (run.status, run.semantic_available, run.finding_count) == (
        RunStatus.COMPLETED,
        False,
        3,
    )


async def test_a_masking_failure_disables_semantic_matching_only(harness: Harness) -> None:
    m3 = ReconciliationHarness(harness, masker=FailingMasker())

    _, run = await m3.demo_run()

    assert (run.status, run.semantic_available, m3.embeddings.texts) == (
        RunStatus.COMPLETED,
        False,
        [],
    )


async def test_no_unmasked_identifier_reaches_the_embedding_service(
    m3: ReconciliationHarness,
) -> None:
    user = await m3.user()
    document_id = await m3.confirmed_certificate(user)
    imported = await m3.imported(user, WITH_IDENTIFIERS)

    await m3.reconciled(user, [document_id], [imported.import_id])

    assert m3.embeddings.texts
    assert not [text for text in m3.embeddings.texts for found in IDENTIFIERS if found in text]


async def test_a_rerun_with_new_thresholds_leaves_the_first_report_as_it_was(
    m3: ReconciliationHarness,
) -> None:
    user, first = await m3.demo_run()
    first_findings = dict(m3.harness.store.state.reconciliation.findings)

    rerun = await m3.runs.rerun(
        user.user_id, first.run_id, Thresholds(match_threshold=0.99, probable_threshold=0.95)
    )
    await m3.run_runner.run(m3.harness.job_queue.runs[-1])

    state = m3.harness.store.state.reconciliation
    assert state.runs[rerun.run_id].thresholds.match_threshold == 0.99
    assert {k: v for k, v in state.findings.items() if v.run_id == first.run_id} == first_findings


async def test_a_run_whose_certificate_was_discarded_fails_without_retrying(
    m3: ReconciliationHarness,
) -> None:
    user = await m3.user()
    document_id = await m3.confirmed_certificate(user)
    imported = await m3.imported(user)
    run = await m3.runs.request_run(user.user_id, [document_id], [imported.import_id], Thresholds())
    await m3.harness.documents.discard(user.user_id, document_id)

    result = await m3.run_runner.run(m3.harness.job_queue.runs[-1])

    stored = m3.harness.store.state.reconciliation.runs[run.run_id]
    assert (result.outcome, stored.status, stored.failure_reason) == (
        RunOutcome.GAVE_UP,
        RunStatus.FAILED,
        "inputs_unavailable",
    )


async def test_a_run_stopped_by_consent_withdrawal_is_skipped(m3: ReconciliationHarness) -> None:
    user = await m3.user()
    document_id = await m3.confirmed_certificate(user)
    imported = await m3.imported(user)
    await m3.runs.request_run(user.user_id, [document_id], [imported.import_id], Thresholds())
    await m3.consent.withdraw(user.user_id, consequences_confirmed=True)

    result = await m3.run_runner.run(m3.harness.job_queue.runs[-1])

    assert result.outcome is RunOutcome.SKIPPED


async def test_a_run_that_keeps_crashing_fails_after_three_attempts(
    m3: ReconciliationHarness, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await m3.user()
    document_id = await m3.confirmed_certificate(user)
    imported = await m3.imported(user)
    run = await m3.runs.request_run(user.user_id, [document_id], [imported.import_id], Thresholds())

    def crash(*_args: object) -> object:
        raise RuntimeError("bug")

    monkeypatch.setattr(match, "fuzzy_scores", crash)
    job_id = m3.harness.job_queue.runs[-1]
    outcomes = [(await m3.run_runner.run(job_id)).outcome for _ in range(3)]

    stored = m3.harness.store.state.reconciliation.runs[run.run_id]
    job = m3.harness.store.state.jobs[job_id]
    assert outcomes == [RunOutcome.RETRY, RunOutcome.RETRY, RunOutcome.GAVE_UP]
    assert (stored.status, stored.failure_reason, job.status) == (
        RunStatus.FAILED,
        "processing_failed",
        JobStatus.FAILED,
    )


async def test_a_finished_job_is_not_run_again(m3: ReconciliationHarness) -> None:
    await m3.demo_run()

    result = await m3.run_runner.run(m3.harness.job_queue.runs[-1])

    assert result.outcome is RunOutcome.SKIPPED


# --- FR-REC-01: other documents, and more than one source ----------------------------------

WITHHOLDING = {
    "withholding_agent_name": "Indus Freight Services (Private) Limited",
    "tax_year": "2026",
    "payment_date": "2025-12-15",
    "gross_amount": "480000.00",
    "tax_deducted": "28800.00",
}
INVOICE = {
    "seller_name": "Ravi Office Supplies",
    "invoice_number": "ROS-2026-0193",
    "invoice_date": "2026-03-04",
    "total_excl_tax": "59900.00",
    "total_sales_tax": "10782.00",
    "total_amount": "70682.00",
}
BANK = (
    b"Date,Narration,Amount\n"
    b"16/12/2025,IBFT FROM INDUS FREIGHT SERVICES PVT LTD,480000.00\n"
    b"20/03/2026,IBFT TO RAVI OFFICE SUPPLIES,-70682.00\n"
)
# The same account, scanned: it repeats the invoice payment.
SCANNED = b"Date,Narration,Amount\n20/03/2026,Ibft To Ravi Office Supplies,-70682.00\n"


async def test_a_run_over_a_withholding_certificate_an_invoice_and_two_sources(
    m3: ReconciliationHarness,
) -> None:
    user = await m3.user()
    withholding = await m3.confirmed_document(
        user, DocumentType.WITHHOLDING_CERTIFICATE, WITHHOLDING
    )
    invoice = await m3.confirmed_document(user, DocumentType.INVOICE, INVOICE)
    bank, scanned = await m3.imported(user, BANK), await m3.imported(user, SCANNED)

    run = await m3.reconciled(user, [withholding, invoice], [bank.import_id, scanned.import_id])

    findings = list(m3.harness.store.state.reconciliation.findings.values())
    assert (run.status, run.entry_count, run.matched_count, run.aligned_count) == (
        RunStatus.COMPLETED,
        2,
        2,
        1,
    )
    # The full gross was credited: the certified tax may not have been withheld.
    assert [f.finding_type for f in findings] == [FindingType.TAX_FIELD_MISMATCH]
