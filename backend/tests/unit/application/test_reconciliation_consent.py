"""UC-03 A2.3 for M3: records deleted, imports kept as a trace, findings emptied."""

from __future__ import annotations

from finbot.application.transaction_import_service import ImportUpload
from finbot.domain.enums import ImportStatus, RunStatus
from finbot.domain.models.reconciliation import Thresholds
from tests.fakes.reconciliation import DEMO_STATEMENT, ReconciliationHarness


async def test_withdrawal_shows_how_many_records_and_findings_it_touches(
    m3: ReconciliationHarness,
) -> None:
    user, _ = await m3.demo_run()

    impact = await m3.consent.describe_withdrawal(user.user_id)

    assert (
        impact.affected_records["transaction_records"],
        impact.affected_records["reconciliation_findings"],
    ) == (36, 3)


async def test_withdrawal_deletes_every_record(m3: ReconciliationHarness) -> None:
    user, _ = await m3.demo_run()

    await m3.consent.withdraw(user.user_id, consequences_confirmed=True)

    assert m3.harness.store.state.reconciliation.records == {}


async def test_an_import_keeps_its_filename_and_counts_but_loses_its_key(
    m3: ReconciliationHarness,
) -> None:
    user, run = await m3.demo_run()
    (import_id,) = run.import_ids

    await m3.consent.withdraw(user.user_id, consequences_confirmed=True)

    kept = m3.harness.store.state.reconciliation.imports[import_id]
    assert (kept.source_filename, kept.accepted_count, kept.wrapped_data_key, kept.status) == (
        "statement.csv",
        36,
        None,
        ImportStatus.IMPORTED,
    )


async def test_runs_stay_but_their_findings_lose_their_explanations(
    m3: ReconciliationHarness,
) -> None:
    user, run = await m3.demo_run()

    await m3.consent.withdraw(user.user_id, consequences_confirmed=True)

    state = m3.harness.store.state.reconciliation
    assert state.runs[run.run_id].finding_count == 3
    assert {(f.description, f.comparison) for f in state.findings.values()} == {(None, ())}


async def test_a_queued_run_is_stopped(m3: ReconciliationHarness) -> None:
    user = await m3.user()
    document_id = await m3.confirmed_certificate(user)
    imported = await m3.imported(user)
    run = await m3.runs.request_run(user.user_id, [document_id], [imported.import_id], Thresholds())

    await m3.consent.withdraw(user.user_id, consequences_confirmed=True)

    stopped = m3.harness.store.state.reconciliation.runs[run.run_id]
    assert (stopped.status, stopped.failure_reason) == (
        RunStatus.FAILED,
        "cancelled: consent withdrawn",
    )


async def test_an_unmapped_upload_is_cancelled_and_its_file_deleted(
    m3: ReconciliationHarness,
) -> None:
    user = await m3.user()
    preview = await m3.imports.upload(ImportUpload(user.user_id, "s.csv", DEMO_STATEMENT))

    await m3.consent.withdraw(user.user_id, consequences_confirmed=True)

    kept = m3.harness.store.state.reconciliation.imports[preview.transaction_import.import_id]
    assert (kept.status, m3.harness.blobs.blobs) == (ImportStatus.CANCELLED, {})


async def test_regranting_consent_restores_nothing(m3: ReconciliationHarness) -> None:
    user, _ = await m3.demo_run()
    await m3.consent.withdraw(user.user_id, consequences_confirmed=True)

    await m3.consent.grant(user.user_id)

    assert m3.harness.store.state.reconciliation.records == {}
