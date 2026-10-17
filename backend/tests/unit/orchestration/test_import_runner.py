"""UC-07 steps 5-8, E3.5, E4.6 and A2.7: storing the rows in batches, in the worker."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import timedelta

import pytest

from finbot.application.transaction_import_service import ImportUpload
from finbot.domain.enums import AuditAction, ImportStatus, JobStatus, RecordField
from finbot.domain.models.transaction import (
    UNMAPPED_IMPORT_LIFETIME,
    ColumnMapping,
    RejectedRow,
    TransactionImport,
    record_context,
)
from finbot.domain.models.user import User
from finbot.orchestration import import_runner
from finbot.orchestration.job_records import RunOutcome
from finbot.services.reconciliation.record_file import RecordRow
from finbot.services.reconciliation.record_rows import RowVerdicts, validate_rows
from tests.fakes.reconciliation import DEMO_STATEMENT, ReconciliationHarness

WITH_BAD_ROWS = (
    b"Date,Narration,Amount\n"
    b'28/07/2025,SALARY JULY,"261,166.00"\n'
    b"31/02/2025,SALARY BAD DATE,1\n"
    b"28/08/2025,SALARY AUGUST,twelve\n"
    b'28/09/2025,SALARY SEPTEMBER,"261,166.00"\n'
)


async def _queued(m3: ReconciliationHarness, file: bytes) -> tuple[User, TransactionImport]:
    user = await m3.user()
    preview = await m3.imports.upload(ImportUpload(user.user_id, "statement.csv", file))
    importing = await m3.imports.confirm_mapping(
        user.user_id, preview.transaction_import.import_id, preview.proposal
    )
    return user, importing


def _stored(m3: ReconciliationHarness, transaction_import: TransactionImport) -> TransactionImport:
    return m3.harness.store.state.reconciliation.imports[transaction_import.import_id]


async def test_every_row_of_the_demo_statement_is_stored(m3: ReconciliationHarness) -> None:
    user = await m3.user()

    imported = await m3.imported(user)

    assert (imported.status, imported.accepted_count, imported.rejected_count) == (
        ImportStatus.IMPORTED,
        36,
        0,
    )


async def test_record_text_is_stored_encrypted_and_bound_to_its_record(
    m3: ReconciliationHarness,
) -> None:
    imported = await m3.imported(await m3.user())
    record = min(m3.harness.store.state.reconciliation.records.values(), key=lambda r: r.row_number)
    cipher = m3.harness.cipher
    assert imported.wrapped_data_key is not None

    narration = cipher.decrypt(
        cipher.unwrap(imported.wrapped_data_key),
        record.description,
        context=record_context(record.record_id, RecordField.DESCRIPTION),
    )

    assert (b"ELECTRICITY" in record.description, narration) == (
        False,
        b"ELECTRICITY BILL PAYMENT",
    )


async def test_the_uploaded_file_is_deleted_once_imported(m3: ReconciliationHarness) -> None:
    await m3.imported(await m3.user())

    assert m3.harness.blobs.blobs == {}


async def test_bad_rows_are_rejected_and_the_rest_imported(m3: ReconciliationHarness) -> None:
    _, importing = await _queued(m3, WITH_BAD_ROWS)

    await m3.import_runner.run(m3.harness.job_queue.imports[-1])

    stored = _stored(m3, importing)
    assert (stored.accepted_count, stored.rejected_rows) == (
        2,
        (
            RejectedRow(3, "invalid_date", RecordField.DATE),
            RejectedRow(4, "invalid_amount", RecordField.AMOUNT),
        ),
    )


async def test_the_rejected_rows_can_be_downloaded_with_their_reasons(
    m3: ReconciliationHarness,
) -> None:
    user, importing = await _queued(m3, WITH_BAD_ROWS)
    await m3.import_runner.run(m3.harness.job_queue.imports[-1])

    content = await m3.imports.rejected_rows_file(user.user_id, importing.import_id)

    lines = content.decode("utf-8-sig").splitlines()
    assert lines[1:] == [
        "31/02/2025,SALARY BAD DATE,1,3,date: invalid_date",
        "28/08/2025,SALARY AUGUST,twelve,4,amount: invalid_amount",
    ]


async def test_the_import_is_audited_with_its_counts(m3: ReconciliationHarness) -> None:
    await m3.imported(await m3.user())

    entry = m3.harness.store.state.audit[-1]
    assert (entry.action, entry.details["accepted"], entry.details["rejected"]) == (
        AuditAction.TRANSACTIONS_IMPORTED,
        36,
        0,
    )


@pytest.mark.parametrize(("batch_rows", "batches"), [(10, 4), (5_000, 1)])
async def test_rows_are_committed_one_batch_at_a_time(
    m3: ReconciliationHarness, monkeypatch: pytest.MonkeyPatch, batch_rows: int, batches: int
) -> None:
    monkeypatch.setattr(import_runner, "IMPORT_BATCH_ROWS", batch_rows)
    await _queued(m3, DEMO_STATEMENT)
    before = m3.harness.store.commits

    await m3.import_runner.run(m3.harness.job_queue.imports[-1])

    # Starting the job, each batch, completing the import, finishing the job.
    assert m3.harness.store.commits - before == 1 + batches + 1 + 1


async def test_a_retried_import_never_stores_a_row_twice(
    m3: ReconciliationHarness, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(import_runner, "IMPORT_BATCH_ROWS", 10)
    _, importing = await _queued(m3, DEMO_STATEMENT)
    calls = {"count": 0}

    def failing_second_batch(
        headers: Sequence[str], rows: Sequence[RecordRow], mapping: ColumnMapping
    ) -> RowVerdicts:
        calls["count"] += 1
        if calls["count"] == 2:
            raise RuntimeError("worker crashed")
        return validate_rows(headers, rows, mapping)

    monkeypatch.setattr(import_runner, "validate_rows", failing_second_batch)
    first = await m3.import_runner.run(m3.harness.job_queue.imports[-1])
    second = await m3.import_runner.run(m3.harness.job_queue.imports[-1])

    records = m3.harness.store.state.reconciliation.records.values()
    assert (first.outcome, second.outcome, len(records)) == (
        RunOutcome.RETRY,
        RunOutcome.FINISHED,
        36,
    )
    assert _stored(m3, importing).accepted_count == 36


async def test_an_import_that_keeps_failing_is_given_up_and_cleaned(
    m3: ReconciliationHarness, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, importing = await _queued(m3, DEMO_STATEMENT)

    def crash(*_args: object) -> object:
        raise RuntimeError("worker crashed")

    monkeypatch.setattr(import_runner, "validate_rows", crash)
    outcomes = [
        (await m3.import_runner.run(m3.harness.job_queue.imports[-1])).outcome for _ in range(3)
    ]

    stored = _stored(m3, importing)
    assert outcomes == [RunOutcome.RETRY, RunOutcome.RETRY, RunOutcome.GAVE_UP]
    assert (stored.status, stored.failure_reason, m3.harness.blobs.blobs) == (
        ImportStatus.FAILED,
        "processing_failed",
        {},
    )


async def test_a_cancelled_import_is_skipped(m3: ReconciliationHarness) -> None:
    user, _ = await _queued(m3, DEMO_STATEMENT)
    await m3.consent.withdraw(user.user_id, consequences_confirmed=True)

    result = await m3.import_runner.run(m3.harness.job_queue.imports[-1])

    assert result.outcome is RunOutcome.SKIPPED


async def test_an_upload_left_unmapped_for_a_day_expires(m3: ReconciliationHarness) -> None:
    user = await m3.user()
    preview = await m3.imports.upload(ImportUpload(user.user_id, "statement.csv", DEMO_STATEMENT))
    m3.harness.clock.advance(UNMAPPED_IMPORT_LIFETIME + timedelta(minutes=1))

    expired = await m3.import_runner.expire_unmapped()

    stored = _stored(m3, preview.transaction_import)
    assert (expired, stored.status, stored.wrapped_data_key, m3.harness.blobs.blobs) == (
        1,
        ImportStatus.EXPIRED,
        None,
        {},
    )


async def test_a_fresh_upload_does_not_expire(m3: ReconciliationHarness) -> None:
    user = await m3.user()
    await m3.imports.upload(ImportUpload(user.user_id, "statement.csv", DEMO_STATEMENT))

    assert await m3.import_runner.expire_unmapped() == 0


async def test_the_job_succeeds_once_the_rows_are_stored(m3: ReconciliationHarness) -> None:
    await m3.imported(await m3.user())

    (job,) = m3.harness.store.state.jobs.values()
    assert (job.status, job.attempt_count) == (JobStatus.SUCCEEDED, 1)
