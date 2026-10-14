"""Transaction imports and records against real PostgreSQL, including their constraints."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from finbot.domain.enums import (
    DateFormat,
    ImportFileFormat,
    ImportStatus,
    JobStatus,
    JobType,
    RecordField,
    UserRole,
)
from finbot.domain.models.job import Job
from finbot.domain.models.transaction import (
    ColumnMapping,
    RejectedRow,
    TransactionImport,
    TransactionRecord,
    header_signature,
    import_storage_ref,
)
from finbot.domain.models.user import User
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork

pytestmark = pytest.mark.integration

NOW = datetime(2026, 10, 14, 9, 0, tzinfo=UTC)
HEADERS = ("Transaction Date", "Narration", "Amount (PKR)")
MAPPING = ColumnMapping(
    {
        RecordField.DATE: "Transaction Date",
        RecordField.DESCRIPTION: "Narration",
        RecordField.AMOUNT: "Amount (PKR)",
    },
    DateFormat.DAY_MONTH_YEAR,
)
SessionFactory = async_sessionmaker[AsyncSession]


async def _new_user(session_factory: SessionFactory) -> UUID:
    user = User(
        user_id=uuid4(),
        full_name="Import Test",
        email=f"imports.{uuid4().hex}@example.test",
        password_hash="$2b$04$hash",
        role=UserRole.CITIZEN,
        created_at=NOW,
    )
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.users.add(user)
        await unit.commit()
    return user.user_id


def _import(user_id: UUID, uploaded_at: datetime = NOW) -> TransactionImport:
    import_id = uuid4()
    return TransactionImport(
        import_id=import_id,
        user_id=user_id,
        source_filename="statement.csv",
        file_format=ImportFileFormat.CSV,
        status=ImportStatus.AWAITING_MAPPING,
        headers=HEADERS,
        header_signature=header_signature(HEADERS),
        total_rows=3,
        uploaded_at=uploaded_at,
        storage_ref=import_storage_ref(import_id),
        wrapped_data_key=b"\x01wrapped-key",
    )


async def _stored_import(session_factory: SessionFactory) -> TransactionImport:
    stored = _import(await _new_user(session_factory))
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.transactions.add_import(stored)
        await unit.commit()
    return stored


def _record(stored: TransactionImport, row_number: int) -> TransactionRecord:
    return TransactionRecord(
        record_id=uuid4(),
        user_id=stored.user_id,
        import_id=stored.import_id,
        row_number=row_number,
        record_date=date(2025, 7, 28),
        amount=Decimal("261166.00"),
        description=b"\x01sealed-narration",
        category="Salary",
        counterparty=b"\x01sealed-counterparty",
    )


def _finished(stored: TransactionImport) -> TransactionImport:
    importing = stored.mapping_confirmed(MAPPING).batch_stored(accepted=2, rejected=1)
    return importing.imported(
        NOW + timedelta(minutes=1),
        (RejectedRow(3, "invalid_amount", RecordField.AMOUNT),),
        b"\x01sealed-rejected-values",
    )


async def test_an_import_round_trips(session_factory: SessionFactory) -> None:
    stored = await _stored_import(session_factory)

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        loaded = await unit.transactions.get_import(stored.import_id)

    assert loaded == stored


async def test_a_finished_import_keeps_its_mapping_counts_and_rejected_rows(
    session_factory: SessionFactory,
) -> None:
    stored = await _stored_import(session_factory)
    finished = _finished(stored)

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.transactions.save_import(finished)
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        loaded = await unit.transactions.get_import(stored.import_id)

    assert loaded == finished


async def test_the_latest_finished_mapping_is_proposed_for_the_same_layout(
    session_factory: SessionFactory,
) -> None:
    stored = await _stored_import(session_factory)
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.transactions.save_import(_finished(stored))
        await unit.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        proposed = await unit.transactions.latest_mapping_for(
            stored.user_id, header_signature(HEADERS)
        )

    assert proposed == MAPPING


async def test_an_unfinished_import_proposes_no_mapping(session_factory: SessionFactory) -> None:
    stored = await _stored_import(session_factory)

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        proposed = await unit.transactions.latest_mapping_for(
            stored.user_id, header_signature(HEADERS)
        )

    assert proposed is None


async def test_a_batch_of_records_is_stored_in_file_order(
    session_factory: SessionFactory,
) -> None:
    stored = await _stored_import(session_factory)
    records = [_record(stored, 2), _record(stored, 1)]

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.transactions.add_records(records)
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        loaded = await unit.transactions.list_records([stored.import_id])

    assert loaded == [records[1], records[0]]


async def test_a_corrected_record_is_saved(session_factory: SessionFactory) -> None:
    stored = await _stored_import(session_factory)
    record = _record(stored, 1)
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.transactions.add_records([record])
        await unit.commit()

    corrected = replace(record, amount=Decimal("251166.00"))
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.transactions.save_record(corrected)
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        loaded = await unit.transactions.get_record(record.record_id)

    assert loaded == corrected


async def test_deleting_an_imports_records_reports_how_many(
    session_factory: SessionFactory,
) -> None:
    stored = await _stored_import(session_factory)
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.transactions.add_records([_record(stored, 1), _record(stored, 2)])
        await unit.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        deleted = await unit.transactions.delete_records_for_user(stored.user_id)
        remaining = await unit.transactions.count_records(stored.import_id)
        await unit.commit()

    assert (deleted, remaining) == (2, 0)


async def test_uploads_left_unmapped_are_listed_for_expiry(
    session_factory: SessionFactory,
) -> None:
    user_id = await _new_user(session_factory)
    old = _import(user_id, uploaded_at=NOW - timedelta(days=2))
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.transactions.add_import(old)
        await unit.transactions.add_import(_import(user_id))
        await unit.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        expired = await unit.transactions.list_unmapped_before(NOW - timedelta(days=1))

    assert old.import_id in {found.import_id for found in expired}
    assert all(found.uploaded_at < NOW - timedelta(days=1) for found in expired)


async def test_import_and_reconciliation_jobs_can_be_recorded(
    session_factory: SessionFactory,
) -> None:
    stored = await _stored_import(session_factory)
    jobs = [
        Job(uuid4(), job_type, stored.import_id, stored.user_id, JobStatus.QUEUED, NOW)
        for job_type in (JobType.TRANSACTION_IMPORT, JobType.RECONCILIATION)
    ]

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        for job in jobs:
            await unit.jobs.add(job)
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        loaded = [await unit.jobs.get(job.job_id) for job in jobs]

    assert loaded == jobs


async def test_a_finished_import_cannot_keep_its_uploaded_file(
    engine: AsyncEngine, session_factory: SessionFactory
) -> None:
    stored = await _stored_import(session_factory)

    with pytest.raises(IntegrityError, match="finished_holds_no_file"):
        async with engine.begin() as connection:
            await connection.execute(
                text("UPDATE transaction_imports SET status = 'EXPIRED' WHERE import_id = :id"),
                {"id": stored.import_id},
            )


async def test_counts_that_do_not_add_up_are_refused(
    engine: AsyncEngine, session_factory: SessionFactory
) -> None:
    stored = await _stored_import(session_factory)

    with pytest.raises(IntegrityError, match="counts_add_up"):
        async with engine.begin() as connection:
            await connection.execute(
                text("UPDATE transaction_imports SET accepted_count = 2 WHERE import_id = :id"),
                {"id": stored.import_id},
            )


async def test_an_import_without_a_key_cannot_keep_rejected_values(
    engine: AsyncEngine, session_factory: SessionFactory
) -> None:
    stored = await _stored_import(session_factory)

    with pytest.raises(IntegrityError, match="no_key_no_content"):
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    "UPDATE transaction_imports SET encrypted_data_key = NULL,"
                    " storage_ref = NULL, rejected_values = 'x' WHERE import_id = :id"
                ),
                {"id": stored.import_id},
            )
