"""UC-04 steps 1-3 and A3.11: accepting an upload, and discarding a document.

Everything that can be checked cheaply is checked before anything is stored:
the size, the file's real type by signature, that it opens, its page count,
and that consent is on record (UC-04 E1.2, A1.2). The file is then encrypted
with a fresh data key, stored, recorded in the Uploaded state with a queued
ingestion job, and handed to the worker. Reading it is the worker's job.

Discard is a soft delete (brief section 7): the row and its audit trail are
kept, while the wrapped key, the extracted fields and the encrypted files go.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

import structlog

from finbot.domain.enums import AuditAction, DocumentStatus, DocumentType, JobStatus, JobType
from finbot.domain.exceptions import (
    ConsentRequiredError,
    DocumentNotFoundError,
    FileTooLargeError,
    ServiceUnavailableError,
    UnsupportedFileError,
)
from finbot.domain.models.audit import AuditEntry, document_event
from finbot.domain.models.document import (
    DOCUMENT_PARTS,
    MAX_UPLOAD_BYTES,
    ORIGINAL_PART,
    FinancialDocument,
    part_context,
    part_ref,
    storage_ref_for,
)
from finbot.domain.models.job import Job
from finbot.interfaces.blob_store import IBlobStore
from finbot.interfaces.clock import IClock
from finbot.interfaces.document_cipher import IDocumentCipher
from finbot.interfaces.job_queue import IJobQueue
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork, UnitOfWorkFactory
from finbot.services.document_intelligence.page_renderer import (
    MAX_PAGES,
    UnreadableDocumentError,
    count_pages,
    detect_mime_type,
)

DISCARDED_BY_OWNER = "cancelled: document discarded"

_logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class UploadCommand:
    """UC-04 step 1: what the user chose."""

    user_id: UUID
    document_type: DocumentType
    tax_year: int
    file: bytes


class DocumentService:
    """Upload and discard. Field review lives in ``DocumentReviewService``."""

    def __init__(
        self,
        *,
        unit_of_work: UnitOfWorkFactory,
        blob_store: IBlobStore,
        cipher: IDocumentCipher,
        job_queue: IJobQueue,
        clock: IClock,
    ) -> None:
        """Everything is injected; this class reads no configuration."""
        self._unit_of_work = unit_of_work
        self._blobs = blob_store
        self._cipher = cipher
        self._job_queue = job_queue
        self._clock = clock

    async def upload(self, command: UploadCommand) -> FinancialDocument:
        """Validate, encrypt, store and queue for processing."""
        mime_type = await _validated_mime_type(command.file)
        now = self._clock.now()
        document_id = uuid4()
        storage_ref = storage_ref_for(document_id)
        data_key = self._cipher.new_data_key()
        document = FinancialDocument(
            document_id=document_id,
            user_id=command.user_id,
            document_type=command.document_type,
            tax_year=command.tax_year,
            mime_type=mime_type,
            status=DocumentStatus.UPLOADED,
            uploaded_at=now,
            storage_ref=storage_ref,
            wrapped_data_key=data_key.wrapped,
        )
        job = Job(
            job_id=uuid4(),
            job_type=JobType.DOCUMENT_INGESTION,
            subject_id=document_id,
            user_id=command.user_id,
            status=JobStatus.QUEUED,
            queued_at=now,
        )
        # Checked before storing anything, and again in the transaction below,
        # in case consent is withdrawn while the file is being written.
        async with self._unit_of_work() as unit:
            await _require_consent(unit, command.user_id)
        sealed = self._cipher.encrypt(
            data_key.plaintext, command.file, context=part_context(document_id, ORIGINAL_PART)
        )
        await self._blobs.put(part_ref(storage_ref, ORIGINAL_PART), sealed)
        try:
            async with self._unit_of_work() as unit:
                await _require_consent(unit, command.user_id)
                await unit.documents.add(document)
                await unit.jobs.add(job)
                await unit.audit.record(_audit(AuditAction.DOCUMENT_UPLOADED, document, now))
                await unit.commit()
        except BaseException:
            await self._blobs.delete(part_ref(storage_ref, ORIGINAL_PART))
            raise
        await self._schedule(job)
        return document

    async def discard(self, user_id: UUID, document_id: UUID) -> FinancialDocument:
        """UC-04 A3.11: unrecoverable content, retained record."""
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            document = await owned_document(unit, user_id, document_id, for_update=True)
            storage_ref = document.storage_ref
            discarded = document.discarded(now)
            await unit.documents.save(discarded)
            await unit.documents.delete_fields(document_id)
            for job in await unit.jobs.list_unfinished_for_user(user_id):
                if job.subject_id == document_id:
                    await unit.jobs.save(job.failed(now, DISCARDED_BY_OWNER))
            await unit.audit.record(_audit(AuditAction.DOCUMENT_DISCARDED, discarded, now))
            await unit.commit()
        if storage_ref is not None:
            await destroy_parts(self._blobs, storage_ref)
        return discarded

    async def _schedule(self, job: Job) -> None:
        """Queue the job. If the queue is down, the worker's sweep picks the job up later."""
        try:
            await self._job_queue.enqueue_document_ingestion(job.job_id)
        except ServiceUnavailableError:
            _logger.warning("ingestion_enqueue_deferred", job_id=str(job.job_id))


async def owned_document(
    unit: IUnitOfWork, user_id: UUID, document_id: UUID, *, for_update: bool = False
) -> FinancialDocument:
    """The user's own, not yet discarded document; anything else is "not found"."""
    document = await unit.documents.get(document_id, for_update=for_update)
    if document is None or document.user_id != user_id or document.discarded_at is not None:
        raise DocumentNotFoundError("no such document for this user")
    return document


async def destroy_parts(blobs: IBlobStore, storage_ref: str) -> None:
    """Delete every encrypted part. Content is already unrecoverable once the key is gone."""
    for part in DOCUMENT_PARTS:
        await blobs.delete(part_ref(storage_ref, part))


async def _validated_mime_type(file: bytes) -> str:
    if len(file) > MAX_UPLOAD_BYTES:
        raise FileTooLargeError("file exceeds 10 MB")
    mime_type = detect_mime_type(file)
    if mime_type is None:
        raise UnsupportedFileError("not a PDF, JPEG or PNG")
    try:
        pages = await asyncio.to_thread(count_pages, file, mime_type)
    except UnreadableDocumentError as error:
        raise UnsupportedFileError("file cannot be opened") from error
    if pages > MAX_PAGES:
        raise UnsupportedFileError("too many pages")
    return mime_type


async def _require_consent(unit: IUnitOfWork, user_id: UUID) -> None:
    user = await unit.users.get(user_id)
    if user is None or not user.has_consent:
        raise ConsentRequiredError("processing consent is not on record")


def _audit(action: AuditAction, document: FinancialDocument, now: datetime) -> AuditEntry:
    return document_event(
        action,
        now,
        actor_id=document.user_id,
        document_id=document.document_id,
        document_type=document.document_type.value,
        tax_year=document.tax_year,
    )
