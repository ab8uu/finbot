"""UC-04 steps 1-3 (upload) and A3.11 (discard)."""

from __future__ import annotations

import pytest

from finbot.application.document_service import UploadCommand
from finbot.domain.enums import AuditAction, DocumentStatus, DocumentType, JobStatus
from finbot.domain.exceptions import (
    ConsentRequiredError,
    DocumentNotFoundError,
    FileTooLargeError,
    ServiceUnavailableError,
    UnsupportedFileError,
)
from finbot.domain.models.document import (
    MAX_UPLOAD_BYTES,
    ORIGINAL_PART,
    FinancialDocument,
    part_context,
    part_ref,
)
from tests.fakes.harness import Harness
from tests.unit.services.document_intelligence.images import encoded, pdf_with_pages, text_page

PNG = encoded(text_page(), "PNG")


async def _upload(harness: Harness, file: bytes = PNG) -> FinancialDocument:
    user = await harness.register_with_consent()
    return await harness.documents.upload(
        UploadCommand(user.user_id, DocumentType.SALARY_CERTIFICATE, 2026, file)
    )


async def test_an_upload_is_stored_in_the_uploaded_state(harness: Harness) -> None:
    document = await _upload(harness)

    stored = harness.store.state.documents[document.document_id]
    assert (stored.status, stored.mime_type, stored.tax_year) == (
        DocumentStatus.UPLOADED,
        "image/png",
        2026,
    )


async def test_the_file_is_stored_encrypted_under_its_own_key(harness: Harness) -> None:
    document = await _upload(harness)

    sealed = harness.blobs.blobs[part_ref(document.storage_ref or "", ORIGINAL_PART)]
    assert PNG not in sealed
    assert document.wrapped_data_key is not None
    key = harness.cipher.unwrap(document.wrapped_data_key)
    context = part_context(document.document_id, ORIGINAL_PART)
    assert harness.cipher.decrypt(key, sealed, context=context) == PNG


async def test_an_ingestion_job_is_recorded_and_scheduled(harness: Harness) -> None:
    document = await _upload(harness)

    (job,) = harness.store.state.jobs.values()
    assert (job.subject_id, job.status) == (document.document_id, JobStatus.QUEUED)
    assert harness.job_queue.enqueued == [job.job_id]


async def test_the_upload_is_audited_without_content(harness: Harness) -> None:
    document = await _upload(harness)

    entry = harness.store.state.audit[-1]
    assert entry.action is AuditAction.DOCUMENT_UPLOADED
    assert entry.details == {
        "document_id": str(document.document_id),
        "document_type": "SALARY_CERTIFICATE",
        "tax_year": 2026,
    }


async def test_an_unreachable_queue_still_accepts_the_upload(harness: Harness) -> None:
    harness.job_queue.is_unavailable = True

    document = await _upload(harness)

    assert document.document_id in harness.store.state.documents
    assert next(iter(harness.store.state.jobs.values())).status is JobStatus.QUEUED


async def test_without_consent_nothing_is_stored(harness: Harness) -> None:
    user = await harness.register_verified()

    with pytest.raises(ConsentRequiredError):
        await harness.documents.upload(
            UploadCommand(user.user_id, DocumentType.SALARY_CERTIFICATE, 2026, PNG)
        )

    assert (harness.store.state.documents, harness.blobs.blobs) == ({}, {})


@pytest.mark.parametrize(
    ("file", "error"),
    [
        (b"x" * (MAX_UPLOAD_BYTES + 1), FileTooLargeError),
        (b"MZ an executable", UnsupportedFileError),
        (b"%PDF-1.7 broken", UnsupportedFileError),
        (pdf_with_pages(6), UnsupportedFileError),
    ],
    ids=["too-large", "not-a-document", "corrupt-pdf", "too-many-pages"],
)
async def test_unacceptable_files_are_refused_before_storing(
    harness: Harness, file: bytes, error: type[Exception]
) -> None:
    with pytest.raises(error):
        await _upload(harness, file)

    assert harness.blobs.blobs == {}


async def test_a_failed_save_leaves_no_orphaned_file(harness: Harness) -> None:
    user = await harness.register_with_consent()
    harness.store.is_unavailable = True

    with pytest.raises(ServiceUnavailableError):
        await harness.documents.upload(
            UploadCommand(user.user_id, DocumentType.SALARY_CERTIFICATE, 2026, PNG)
        )

    assert harness.blobs.blobs == {}


async def test_discarding_keeps_the_record_and_destroys_the_content(harness: Harness) -> None:
    document = await _upload(harness)

    await harness.documents.discard(document.user_id, document.document_id)

    stored = harness.store.state.documents[document.document_id]
    assert (stored.status, stored.wrapped_data_key) == (DocumentStatus.DISCARDED, None)
    assert harness.blobs.blobs == {}
    assert harness.store.state.audit[-1].action is AuditAction.DOCUMENT_DISCARDED


async def test_discarding_cancels_the_pending_ingestion(harness: Harness) -> None:
    document = await _upload(harness)

    await harness.documents.discard(document.user_id, document.document_id)

    (job,) = harness.store.state.jobs.values()
    assert (job.status, job.last_error) == (JobStatus.FAILED, "cancelled: document discarded")


async def test_another_users_document_cannot_be_discarded(harness: Harness) -> None:
    document = await _upload(harness)
    other = await harness.register_with_consent("other@example.test")

    with pytest.raises(DocumentNotFoundError):
        await harness.documents.discard(other.user_id, document.document_id)


async def test_a_discarded_document_cannot_be_discarded_again(harness: Harness) -> None:
    document = await _upload(harness)
    await harness.documents.discard(document.user_id, document.document_id)

    with pytest.raises(DocumentNotFoundError):
        await harness.documents.discard(document.user_id, document.document_id)
