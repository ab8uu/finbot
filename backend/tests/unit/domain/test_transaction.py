"""UC-07: an import's lifecycle, its mapping rules and what survives withdrawal."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from finbot.domain.enums import (
    DateFormat,
    ImportFileFormat,
    ImportStatus,
    RecordField,
)
from finbot.domain.exceptions import FieldValidationError, InvalidImportStateError
from finbot.domain.models.transaction import (
    IMPORT_BATCH_ROWS,
    UNMAPPED_IMPORT_LIFETIME,
    ColumnMapping,
    RejectedRow,
    TransactionImport,
    header_signature,
)

NOW = datetime(2026, 10, 13, 9, 0, tzinfo=UTC)
HEADERS = ("Transaction Date", "Narration", "Amount (PKR)", "Counterparty")
R = RecordField


def _mapping(**columns: str) -> ColumnMapping:
    chosen = {R.DATE: "Transaction Date", R.DESCRIPTION: "Narration", R.AMOUNT: "Amount (PKR)"}
    chosen.update({R(name): header for name, header in columns.items()})
    return ColumnMapping(
        {field: header for field, header in chosen.items() if header}, DateFormat.DAY_MONTH_YEAR
    )


def _import(
    status: ImportStatus = ImportStatus.AWAITING_MAPPING, rows: int = 12
) -> TransactionImport:
    return TransactionImport(
        import_id=uuid4(),
        user_id=uuid4(),
        source_filename="statement.csv",
        file_format=ImportFileFormat.CSV,
        status=status,
        headers=HEADERS,
        header_signature=header_signature(HEADERS),
        total_rows=rows,
        uploaded_at=NOW,
        storage_ref="imports/x/uploaded-file",
        wrapped_data_key=b"wrapped",
    )


def test_the_signature_ignores_case_and_spacing() -> None:
    assert header_signature(["Transaction  Date", "NARRATION"]) == header_signature(
        ["transaction date", "Narration"]
    )


def test_the_signature_depends_on_column_order() -> None:
    assert header_signature(["A", "B"]) != header_signature(["B", "A"])


def test_a_complete_mapping_moves_the_import_to_importing() -> None:
    importing = _import().mapping_confirmed(_mapping(counterparty="Counterparty"))

    assert importing.status is ImportStatus.IMPORTING
    assert importing.mapping is not None
    assert importing.mapping.column_of(R.COUNTERPARTY) == "Counterparty"


@pytest.mark.parametrize("field", ["date", "description", "amount"])
def test_an_unmapped_required_field_stops_the_import(field: str) -> None:
    with pytest.raises(FieldValidationError) as refused:
        _import().mapping_confirmed(_mapping(**{field: ""}))

    assert (refused.value.field, refused.value.reasons) == (f"mapping.{field}", ["required"])


def test_a_mapping_to_a_column_the_file_lacks_is_refused() -> None:
    with pytest.raises(FieldValidationError) as refused:
        _import().mapping_confirmed(_mapping(reference="Cheque No"))

    assert refused.value.reasons == ["unknown_column"]


def test_one_column_cannot_feed_two_fields() -> None:
    with pytest.raises(FieldValidationError) as refused:
        _import().mapping_confirmed(_mapping(counterparty="Narration"))

    assert refused.value.reasons == ["column_used_twice"]


def test_a_mapping_cannot_be_confirmed_twice() -> None:
    importing = _import().mapping_confirmed(_mapping())

    with pytest.raises(InvalidImportStateError):
        importing.mapping_confirmed(_mapping())


def test_batches_accumulate_progress() -> None:
    importing = _import(rows=7_000).mapping_confirmed(_mapping())

    progressed = importing.batch_stored(4_990, 10).batch_stored(1_995, 5)

    assert (progressed.processed_rows, progressed.accepted_count, progressed.rejected_count) == (
        7_000,
        6_985,
        15,
    )


@pytest.mark.parametrize(("rows", "batches"), [(0, 1), (1, 1), (IMPORT_BATCH_ROWS, 1), (12_001, 3)])
def test_rows_are_stored_in_batches_of_five_thousand(rows: int, batches: int) -> None:
    assert _import(rows=rows).batch_count == batches


def test_a_retry_starts_from_the_first_row() -> None:
    importing = _import().mapping_confirmed(_mapping()).batch_stored(10, 2)

    restarted = importing.restarted()

    assert (restarted.processed_rows, restarted.accepted_count, restarted.rejected_count) == (
        0,
        0,
        0,
    )


def test_finishing_keeps_the_rejections_and_drops_the_uploaded_file() -> None:
    rejected = (RejectedRow(4, "invalid_amount", R.AMOUNT),)
    importing = _import().mapping_confirmed(_mapping()).batch_stored(11, 1)

    imported = importing.imported(NOW, rejected, b"sealed")

    assert imported.status is ImportStatus.IMPORTED
    assert (imported.rejected_rows, imported.rejected_values) == (rejected, b"sealed")
    assert imported.storage_ref is None
    assert imported.wrapped_data_key == b"wrapped"  # records stay readable


def test_an_unmapped_upload_expires_after_its_lifetime() -> None:
    upload = _import()

    assert not upload.is_expired(NOW + UNMAPPED_IMPORT_LIFETIME - timedelta(seconds=1))
    assert upload.is_expired(NOW + UNMAPPED_IMPORT_LIFETIME)


def test_expiry_destroys_the_key() -> None:
    expired = _import().expired(NOW)

    assert (expired.status, expired.storage_ref, expired.wrapped_data_key) == (
        ImportStatus.EXPIRED,
        None,
        None,
    )


def test_withdrawal_keeps_the_filename_and_counts_but_not_the_content() -> None:
    imported = (
        _import()
        .mapping_confirmed(_mapping())
        .batch_stored(11, 1)
        .imported(NOW, (RejectedRow(4, "invalid_amount", R.AMOUNT),), b"sealed")
    )

    destroyed = imported.content_destroyed(NOW)

    assert (destroyed.source_filename, destroyed.accepted_count, destroyed.rejected_count) == (
        "statement.csv",
        11,
        1,
    )
    assert (destroyed.wrapped_data_key, destroyed.rejected_values) == (None, None)


def test_withdrawal_cancels_an_unfinished_import() -> None:
    destroyed = _import().content_destroyed(NOW)

    assert destroyed.status is ImportStatus.CANCELLED
    assert destroyed.completed_at == NOW
