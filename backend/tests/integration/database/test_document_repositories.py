"""Documents, fields and jobs against real PostgreSQL, including its privacy constraints."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from finbot.domain.enums import (
    DocumentStatus,
    DocumentType,
    FieldProtection,
    JobStatus,
    JobType,
    UserRole,
)
from finbot.domain.models.document import FinancialDocument
from finbot.domain.models.extracted_field import (
    EncryptedText,
    ExtractedField,
    IssueSeverity,
    PlainValue,
    ProtectedIdentifier,
    SourceRegion,
    ValidationIssue,
)
from finbot.domain.models.job import Job
from finbot.domain.models.user import User
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork

pytestmark = pytest.mark.integration

NOW = datetime(2026, 10, 13, 9, 0, tzinfo=UTC)
SessionFactory = async_sessionmaker[AsyncSession]


async def _new_user(session_factory: SessionFactory) -> UUID:
    user = User(
        user_id=uuid4(),
        full_name="Document Test",
        email=f"docs.{uuid4().hex}@example.test",
        password_hash="$2b$04$hash",
        role=UserRole.CITIZEN,
        created_at=NOW,
    )
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.users.add(user)
        await unit.commit()
    return user.user_id


def _document(user_id: UUID, status: DocumentStatus = DocumentStatus.UPLOADED) -> FinancialDocument:
    document_id = uuid4()
    return FinancialDocument(
        document_id=document_id,
        user_id=user_id,
        document_type=DocumentType.SALARY_CERTIFICATE,
        tax_year=2026,
        mime_type="application/pdf",
        status=status,
        uploaded_at=NOW,
        storage_ref=f"documents/{document_id}",
        wrapped_data_key=b"\x01wrapped-key",
    )


async def _stored_document(session_factory: SessionFactory) -> FinancialDocument:
    document = _document(await _new_user(session_factory))
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.documents.add(document)
        await unit.commit()
    return document


def _fields(document_id: UUID) -> list[ExtractedField]:
    def field(name: str, protection: FieldProtection, value: object) -> ExtractedField:
        return ExtractedField(
            field_id=uuid4(),
            document_id=document_id,
            field_name=name,
            protection=protection,
            original=value,  # type: ignore[arg-type]
            confidence=0.97,
            source_region=SourceRegion(page=1, x=0.4, y=0.26, width=0.13, height=0.02),
            issues=(ValidationIssue("monthly_sum_mismatch", IssueSeverity.WARNING),),
        )

    return [
        field("total_tax_deducted", FieldProtection.PLAIN, PlainValue("466000.00")),
        field("employee_cnic", FieldProtection.IDENTIFIER, ProtectedIdentifier("a" * 64, "92-5")),
        field("employee_name", FieldProtection.ENCRYPTED, EncryptedText(b"\x01ciphertext")),
    ]


async def test_a_document_round_trips(session_factory: SessionFactory) -> None:
    document = await _stored_document(session_factory)

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        loaded = await unit.documents.get(document.document_id)

    assert loaded == document


async def test_every_kind_of_field_value_round_trips(session_factory: SessionFactory) -> None:
    document = await _stored_document(session_factory)
    fields = _fields(document.document_id)

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.documents.replace_fields(document.document_id, fields)
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        loaded = await unit.documents.list_fields(document.document_id)

    assert sorted(loaded, key=lambda f: f.field_name) == sorted(fields, key=lambda f: f.field_name)


async def test_a_correction_is_stored_beside_the_original(session_factory: SessionFactory) -> None:
    document = await _stored_document(session_factory)
    field = _fields(document.document_id)[0]
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.documents.replace_fields(document.document_id, [field])
        await unit.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.documents.save_field(field.corrected_to(PlainValue("466500.00"), ()))
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        (loaded,) = await unit.documents.list_fields(document.document_id)

    assert (loaded.original, loaded.corrected) == (PlainValue("466000.00"), PlainValue("466500.00"))


async def test_discarded_documents_are_hidden_from_the_owner(
    session_factory: SessionFactory,
) -> None:
    document = await _stored_document(session_factory)

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.documents.save(document.discarded(NOW))
        await unit.documents.delete_fields(document.document_id)
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        visible = await unit.documents.list_for_user(document.user_id)
        kept = await unit.documents.get(document.document_id)

    assert visible == []
    assert kept is not None
    assert (kept.status, kept.wrapped_data_key) == (DocumentStatus.DISCARDED, None)


async def test_unfinished_jobs_are_listed_for_cancellation(
    session_factory: SessionFactory,
) -> None:
    document = await _stored_document(session_factory)
    job = Job(
        job_id=uuid4(),
        job_type=JobType.DOCUMENT_INGESTION,
        subject_id=document.document_id,
        user_id=document.user_id,
        status=JobStatus.QUEUED,
        queued_at=NOW,
    )
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.jobs.add(job)
        await unit.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.jobs.save(job.started(NOW))
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        unfinished = await unit.jobs.list_unfinished_for_user(document.user_id)

    assert [(j.job_id, j.status, j.attempt_count) for j in unfinished] == [
        (job.job_id, JobStatus.RUNNING, 1)
    ]


async def _insert_readable_value(
    engine: AsyncEngine, document_id: UUID, protection: str, value: str
) -> None:
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "INSERT INTO extracted_fields (field_id, document_id, field_name, protection,"
                " confidence, is_confirmed, validation_issues, original_value)"
                " VALUES (:id, :doc, 'employee_cnic', :protection, 0.9, false, '[]', :value)"
            ),
            {"id": uuid4(), "doc": document_id, "protection": protection, "value": value},
        )


async def test_an_identifier_field_cannot_hold_readable_text(
    engine: AsyncEngine, session_factory: SessionFactory
) -> None:
    document = await _stored_document(session_factory)

    with pytest.raises(IntegrityError, match="identifier_holds_digest_only"):
        await _insert_readable_value(engine, document.document_id, "IDENTIFIER", "03520-7718492-5")


async def test_an_encrypted_field_cannot_hold_readable_text(
    engine: AsyncEngine, session_factory: SessionFactory
) -> None:
    document = await _stored_document(session_factory)

    with pytest.raises(IntegrityError, match="encrypted_holds_ciphertext_only"):
        await _insert_readable_value(
            engine, document.document_id, "ENCRYPTED", "Areeb Nawaz Khokhar"
        )


async def test_a_discarded_document_cannot_keep_its_key(
    engine: AsyncEngine, session_factory: SessionFactory
) -> None:
    document = await _stored_document(session_factory)

    with pytest.raises(IntegrityError, match="discarded_has_no_key"):
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    "UPDATE financial_documents SET status = 'DISCARDED', discarded_at = now()"
                    " WHERE document_id = :id"
                ),
                {"id": document.document_id},
            )


async def test_a_rejected_document_must_say_why(
    engine: AsyncEngine, session_factory: SessionFactory
) -> None:
    document = await _stored_document(session_factory)

    with pytest.raises(IntegrityError, match="rejected_has_reason"):
        async with engine.begin() as connection:
            await connection.execute(
                text("UPDATE financial_documents SET status = 'REJECTED' WHERE document_id = :id"),
                {"id": document.document_id},
            )
