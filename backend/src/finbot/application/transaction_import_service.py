"""UC-07 Import Transaction Records: upload and preview, confirm the mapping, report.

Upload reads the whole file at once, because every way it can fail to parse
(E1.1) and the row limit (E4.6) must be known before anything is stored. The
file is then kept encrypted under a fresh data key while the user checks the
proposed mapping against real rows (step 4, Qualities). Confirming the
mapping hands the import to the worker, which stores the rows in batches;
nothing is imported until the user has confirmed (E2.4).

A previous import with the same header layout proposes its confirmed mapping
(A1.3); otherwise the mapping is suggested from the header names.
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import PurePosixPath, PureWindowsPath
from uuid import UUID, uuid4

import structlog

from finbot.application.record_access import require_consent
from finbot.domain.enums import AuditAction, ImportStatus, JobStatus, JobType, MappingSource
from finbot.domain.exceptions import (
    FieldValidationError,
    ImportFileTooLargeError,
    ImportNotFoundError,
    InvalidImportStateError,
    ServiceUnavailableError,
)
from finbot.domain.models.audit import import_event
from finbot.domain.models.job import Job
from finbot.domain.models.transaction import (
    MAX_IMPORT_BYTES,
    MAX_SOURCE_FILENAME_LENGTH,
    PREVIEW_ROW_COUNT,
    REJECTED_ROWS_PART,
    UPLOADED_FILE_PART,
    ColumnMapping,
    TransactionImport,
    header_signature,
    import_context,
    import_storage_ref,
)
from finbot.interfaces.blob_store import IBlobStore
from finbot.interfaces.clock import IClock
from finbot.interfaces.document_cipher import IDocumentCipher
from finbot.interfaces.job_queue import IJobQueue
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork, UnitOfWorkFactory
from finbot.services.reconciliation.column_mapper import suggest_mapping
from finbot.services.reconciliation.record_file import RecordTable, read_record_file

_logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ImportUpload:
    """UC-07 step 1: the user's file and what it was called."""

    user_id: UUID
    filename: str
    file: bytes


@dataclass(frozen=True, slots=True)
class ImportPreview:
    """UC-07 steps 2-3: the import, its first rows and the proposed mapping."""

    transaction_import: TransactionImport
    rows: tuple[tuple[str, ...], ...]
    proposal: ColumnMapping
    proposal_source: MappingSource


class TransactionImportService:
    """Everything is injected; this class reads no configuration."""

    def __init__(
        self,
        *,
        unit_of_work: UnitOfWorkFactory,
        blob_store: IBlobStore,
        cipher: IDocumentCipher,
        job_queue: IJobQueue,
        clock: IClock,
    ) -> None:
        """Collaborators come from the composition root."""
        self._unit_of_work = unit_of_work
        self._blobs = blob_store
        self._cipher = cipher
        self._job_queue = job_queue
        self._clock = clock

    async def upload(self, command: ImportUpload) -> ImportPreview:
        """Parse, encrypt and keep the file; propose a mapping. Nothing is imported yet."""
        if len(command.file) > MAX_IMPORT_BYTES:
            raise ImportFileTooLargeError("record file exceeds 20 MB")
        filename = clean_filename(command.filename)
        async with self._unit_of_work() as unit:
            await require_consent(unit, command.user_id)
        table = await asyncio.to_thread(read_record_file, command.file)
        import_id = uuid4()
        data_key = self._cipher.new_data_key()
        storage_ref = import_storage_ref(import_id)
        sealed = self._cipher.encrypt(
            data_key.plaintext,
            command.file,
            context=import_context(import_id, UPLOADED_FILE_PART),
        )
        await self._blobs.put(storage_ref, sealed)
        uploaded = TransactionImport(
            import_id=import_id,
            user_id=command.user_id,
            source_filename=filename,
            file_format=table.file_format,
            status=ImportStatus.AWAITING_MAPPING,
            headers=table.headers,
            header_signature=header_signature(table.headers),
            total_rows=len(table.rows),
            uploaded_at=self._clock.now(),
            storage_ref=storage_ref,
            wrapped_data_key=data_key.wrapped,
        )
        try:
            return await self._record_upload(uploaded, table)
        except BaseException:
            await self._blobs.delete(storage_ref)
            raise

    async def preview(self, user_id: UUID, import_id: UUID) -> ImportPreview:
        """The preview again, for an upload still waiting for its mapping."""
        async with self._unit_of_work() as unit:
            found = await owned_import(unit, user_id, import_id)
            if found.status is not ImportStatus.AWAITING_MAPPING:
                raise InvalidImportStateError("the mapping is already confirmed")
            table = await self._read_upload(found)
            proposal, source = await _proposal(unit, user_id, table)
        return ImportPreview(found, _preview_rows(table), proposal, source)

    async def confirm_mapping(
        self, user_id: UUID, import_id: UUID, mapping: ColumnMapping
    ) -> TransactionImport:
        """UC-07 step 4 and E2.4: a complete mapping starts the import; nothing else does."""
        now = self._clock.now()
        job = Job(uuid4(), JobType.TRANSACTION_IMPORT, import_id, user_id, JobStatus.QUEUED, now)
        async with self._unit_of_work() as unit:
            await require_consent(unit, user_id)
            found = await owned_import(unit, user_id, import_id, for_update=True)
            if found.is_expired(now):
                raise InvalidImportStateError("the upload expired before it was mapped")
            importing = found.mapping_confirmed(mapping)
            await unit.transactions.save_import(importing)
            await unit.jobs.add(job)
            await unit.audit.record(
                import_event(
                    AuditAction.TRANSACTIONS_MAPPING_CONFIRMED,
                    now,
                    actor_id=user_id,
                    import_id=import_id,
                    mapped_fields=len(mapping.columns),
                    batches=importing.batch_count,
                )
            )
            await unit.commit()
        await self._schedule(job)
        return importing

    async def list_imports(self, user_id: UUID) -> Sequence[TransactionImport]:
        """The user's imports, newest first."""
        async with self._unit_of_work() as unit:
            return await unit.transactions.list_imports_for_user(user_id)

    async def get_import(self, user_id: UUID, import_id: UUID) -> TransactionImport:
        """One import, polled for progress while it is being stored (E4.6)."""
        async with self._unit_of_work() as unit:
            return await owned_import(unit, user_id, import_id)

    async def rejected_rows_file(self, user_id: UUID, import_id: UUID) -> bytes:
        """A2.7: just the rejected rows, with the reason on each, to correct and re-import."""
        async with self._unit_of_work() as unit:
            found = await owned_import(unit, user_id, import_id)
        if found.rejected_values is None or found.wrapped_data_key is None:
            raise ImportNotFoundError("this import has no rejected rows to download")
        return self._cipher.decrypt(
            self._cipher.unwrap(found.wrapped_data_key),
            found.rejected_values,
            context=import_context(import_id, REJECTED_ROWS_PART),
        )

    async def _record_upload(
        self, uploaded: TransactionImport, table: RecordTable
    ) -> ImportPreview:
        async with self._unit_of_work() as unit:
            await require_consent(unit, uploaded.user_id)
            proposal, source = await _proposal(unit, uploaded.user_id, table)
            uploaded = replace(uploaded, mapping_source=source)
            await unit.transactions.add_import(uploaded)
            await unit.audit.record(
                import_event(
                    AuditAction.TRANSACTIONS_UPLOADED,
                    uploaded.uploaded_at,
                    actor_id=uploaded.user_id,
                    import_id=uploaded.import_id,
                    file_format=uploaded.file_format.value,
                    rows=uploaded.total_rows,
                    proposal=source.value,
                )
            )
            await unit.commit()
        return ImportPreview(uploaded, _preview_rows(table), proposal, source)

    async def _read_upload(self, found: TransactionImport) -> RecordTable:
        if found.storage_ref is None or found.wrapped_data_key is None:
            raise InvalidImportStateError("the uploaded file is no longer held")
        sealed = await self._blobs.get(found.storage_ref)
        file = self._cipher.decrypt(
            self._cipher.unwrap(found.wrapped_data_key),
            sealed,
            context=import_context(found.import_id, UPLOADED_FILE_PART),
        )
        return await asyncio.to_thread(read_record_file, file)

    async def _schedule(self, job: Job) -> None:
        """Queue the job; if the queue is down, the worker's sweep picks it up later."""
        try:
            await self._job_queue.enqueue_transaction_import(job.job_id)
        except ServiceUnavailableError:
            _logger.warning("import_enqueue_deferred", job_id=str(job.job_id))


async def owned_import(
    unit: IUnitOfWork, user_id: UUID, import_id: UUID, *, for_update: bool = False
) -> TransactionImport:
    """The user's own import; anyone else's answers exactly like a missing one."""
    found = await unit.transactions.get_import(import_id, for_update=for_update)
    if found is None or found.user_id != user_id:
        raise ImportNotFoundError("no such import for this user")
    return found


def clean_filename(filename: str) -> str:
    """Just the file's own name: no directories, no control characters, bounded length."""
    name = PureWindowsPath(PurePosixPath(filename).name).name
    name = "".join(character for character in name if character.isprintable()).strip()
    if not name:
        raise FieldValidationError("filename", ["required"])
    return name[:MAX_SOURCE_FILENAME_LENGTH]


async def _proposal(
    unit: IUnitOfWork, user_id: UUID, table: RecordTable
) -> tuple[ColumnMapping, MappingSource]:
    previous = await unit.transactions.latest_mapping_for(user_id, header_signature(table.headers))
    if previous is not None and _fits(previous, table.headers):
        return previous, MappingSource.PREVIOUS_IMPORT
    return suggest_mapping(table.headers, [r.cells for r in table.rows]), MappingSource.SUGGESTED


def _fits(mapping: ColumnMapping, headers: Sequence[str]) -> bool:
    """A layout that matches only after case folding must still name real columns."""
    try:
        mapping.check_against(headers)
    except FieldValidationError:
        return False
    return True


def _preview_rows(table: RecordTable) -> tuple[tuple[str, ...], ...]:
    return tuple(row.cells for row in table.rows[:PREVIEW_ROW_COUNT])
