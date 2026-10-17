"""UC-07 steps 1-4, A1.3, E1.1, E2.4 and the precondition checks."""

from __future__ import annotations

from datetime import timedelta
from uuid import uuid4

import pytest

from finbot.application.transaction_import_service import (
    ImportPreview,
    ImportUpload,
    clean_filename,
)
from finbot.domain.enums import (
    AuditAction,
    DateFormat,
    ImportStatus,
    JobType,
    MappingSource,
    RecordField,
)
from finbot.domain.exceptions import (
    ConsentRequiredError,
    FieldValidationError,
    ImportFileError,
    ImportFileTooLargeError,
    ImportNotFoundError,
    InvalidImportStateError,
)
from finbot.domain.models.transaction import (
    MAX_IMPORT_BYTES,
    PREVIEW_ROW_COUNT,
    UNMAPPED_IMPORT_LIFETIME,
    ColumnMapping,
)
from finbot.domain.models.user import User
from tests.fakes.reconciliation import DEMO_STATEMENT, ReconciliationHarness


async def _upload(
    m3: ReconciliationHarness, file: bytes = DEMO_STATEMENT
) -> tuple[User, ImportPreview]:
    user = await m3.user()
    return user, await m3.imports.upload(ImportUpload(user.user_id, "statement.csv", file))


async def test_an_upload_is_previewed_with_a_proposed_mapping(m3: ReconciliationHarness) -> None:
    _, preview = await _upload(m3)

    assert (len(preview.rows), preview.proposal_source, preview.proposal.date_format) == (
        PREVIEW_ROW_COUNT,
        MappingSource.SUGGESTED,
        DateFormat.DAY_MONTH_YEAR,
    )


async def test_nothing_is_imported_until_the_mapping_is_confirmed(
    m3: ReconciliationHarness,
) -> None:
    _, preview = await _upload(m3)

    stored = m3.harness.store.state.reconciliation
    assert (
        stored.imports[preview.transaction_import.import_id].status is ImportStatus.AWAITING_MAPPING
    )
    assert stored.records == {}


async def test_the_uploaded_file_is_kept_only_encrypted(m3: ReconciliationHarness) -> None:
    _, preview = await _upload(m3)

    (sealed,) = m3.harness.blobs.blobs.values()
    assert b"ZARNAB" not in sealed
    assert preview.transaction_import.storage_ref in m3.harness.blobs.blobs


async def test_an_upload_is_audited_without_its_content(m3: ReconciliationHarness) -> None:
    await _upload(m3)

    entry = m3.harness.store.state.audit[-1]
    assert (entry.action, entry.details["rows"], entry.details["file_format"]) == (
        AuditAction.TRANSACTIONS_UPLOADED,
        36,
        "CSV",
    )


async def test_a_file_over_twenty_megabytes_is_refused(m3: ReconciliationHarness) -> None:
    with pytest.raises(ImportFileTooLargeError):
        await _upload(m3, b"x" * (MAX_IMPORT_BYTES + 1))


async def test_an_unparsable_file_stores_nothing(m3: ReconciliationHarness) -> None:
    with pytest.raises(ImportFileError):
        await _upload(m3, b"Date,Narration\n01/07/2025,A,extra\n")

    assert (m3.harness.blobs.blobs, m3.harness.store.state.reconciliation.imports) == ({}, {})


async def test_an_upload_without_consent_is_refused(m3: ReconciliationHarness) -> None:
    user = await m3.harness.register_verified()

    with pytest.raises(ConsentRequiredError):
        await m3.imports.upload(ImportUpload(user.user_id, "statement.csv", DEMO_STATEMENT))


async def test_a_previous_layout_proposes_its_confirmed_mapping(m3: ReconciliationHarness) -> None:
    user = await m3.user()
    first = await m3.imports.upload(ImportUpload(user.user_id, "a.csv", DEMO_STATEMENT))
    chosen = ColumnMapping(
        {
            RecordField.DATE: "Transaction Date",
            RecordField.DESCRIPTION: "Narration",
            RecordField.AMOUNT: "Amount (PKR)",
        },
        DateFormat.DAY_MONTH_YEAR,
    )
    await m3.imports.confirm_mapping(user.user_id, first.transaction_import.import_id, chosen)
    await m3.import_runner.run(m3.harness.job_queue.imports[-1])

    second = await m3.imports.upload(ImportUpload(user.user_id, "b.csv", DEMO_STATEMENT))

    assert (second.proposal_source, second.proposal) == (MappingSource.PREVIOUS_IMPORT, chosen)


async def test_a_mapping_without_a_required_field_cannot_proceed(
    m3: ReconciliationHarness,
) -> None:
    user, preview = await _upload(m3)
    incomplete = ColumnMapping(
        {RecordField.DATE: "Transaction Date", RecordField.AMOUNT: "Amount (PKR)"},
        DateFormat.DAY_MONTH_YEAR,
    )

    with pytest.raises(FieldValidationError) as raised:
        await m3.imports.confirm_mapping(
            user.user_id, preview.transaction_import.import_id, incomplete
        )

    assert (raised.value.field, m3.harness.job_queue.imports) == ("mapping.description", [])


async def test_confirming_the_mapping_queues_the_import(m3: ReconciliationHarness) -> None:
    user, preview = await _upload(m3)

    importing = await m3.imports.confirm_mapping(
        user.user_id, preview.transaction_import.import_id, preview.proposal
    )

    (job,) = m3.harness.store.state.jobs.values()
    assert (importing.status, job.job_type, m3.harness.job_queue.imports) == (
        ImportStatus.IMPORTING,
        JobType.TRANSACTION_IMPORT,
        [job.job_id],
    )


async def test_a_mapping_cannot_be_confirmed_twice(m3: ReconciliationHarness) -> None:
    user, preview = await _upload(m3)
    import_id = preview.transaction_import.import_id
    await m3.imports.confirm_mapping(user.user_id, import_id, preview.proposal)

    with pytest.raises(InvalidImportStateError):
        await m3.imports.confirm_mapping(user.user_id, import_id, preview.proposal)


async def test_an_upload_left_unmapped_for_a_day_cannot_be_confirmed(
    m3: ReconciliationHarness,
) -> None:
    user, preview = await _upload(m3)
    m3.harness.clock.advance(UNMAPPED_IMPORT_LIFETIME + timedelta(minutes=1))

    with pytest.raises(InvalidImportStateError):
        await m3.imports.confirm_mapping(
            user.user_id, preview.transaction_import.import_id, preview.proposal
        )


async def test_the_preview_can_be_shown_again_before_mapping(m3: ReconciliationHarness) -> None:
    user, preview = await _upload(m3)

    again = await m3.imports.preview(user.user_id, preview.transaction_import.import_id)

    assert again.rows == preview.rows


async def test_another_users_import_is_not_found(m3: ReconciliationHarness) -> None:
    _, preview = await _upload(m3)

    with pytest.raises(ImportNotFoundError):
        await m3.imports.get_import(uuid4(), preview.transaction_import.import_id)


async def test_an_import_without_rejections_has_no_download(m3: ReconciliationHarness) -> None:
    user = await m3.user()
    imported = await m3.imported(user)

    with pytest.raises(ImportNotFoundError):
        await m3.imports.rejected_rows_file(user.user_id, imported.import_id)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("C:\\Users\\me\\statement.csv", "statement.csv"), ("../../etc/x.csv", "x.csv")],
)
def test_a_filename_keeps_only_its_own_name(raw: str, expected: str) -> None:
    assert clean_filename(raw) == expected


def test_an_empty_filename_is_refused() -> None:
    with pytest.raises(FieldValidationError):
        clean_filename("  ")
