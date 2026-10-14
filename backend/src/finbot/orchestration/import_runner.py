"""Storing a confirmed import's rows in batches (UC-07 steps 5-8, E3.5, E4.6).

Each batch of at most 5,000 rows is validated, sealed and committed on its
own, together with the import's progress, so the owner's poll reports
progress per batch and a worker crash loses one batch, not the import. A
retried import starts again from the first row: whatever earlier attempts
stored is removed first, so no row is ever stored twice.

This is a job, not a graph: storing rows neither fans out across services
nor branches on confidence (brief section 2), so a state graph would add
ceremony and nothing else. Uploads nobody maps in a day are expired here too.
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import batched
from uuid import UUID

import structlog

from finbot.domain.enums import AuditAction, ImportStatus
from finbot.domain.exceptions import ImportFileError, InvalidImportStateError
from finbot.domain.models.audit import import_event
from finbot.domain.models.job import MAX_JOB_ATTEMPTS, Job
from finbot.domain.models.transaction import (
    IMPORT_BATCH_ROWS,
    REJECTED_ROWS_PART,
    UNMAPPED_IMPORT_LIFETIME,
    UPLOADED_FILE_PART,
    ColumnMapping,
    TransactionImport,
    import_context,
)
from finbot.interfaces.blob_store import IBlobStore
from finbot.interfaces.clock import IClock
from finbot.interfaces.document_cipher import IDocumentCipher
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork, UnitOfWorkFactory
from finbot.orchestration.job_records import (
    RunOutcome,
    RunResult,
    finish_job,
    retry_after,
    start_job,
)
from finbot.services.reconciliation.record_crypto import RecordSealer
from finbot.services.reconciliation.record_file import RecordTable, read_record_file
from finbot.services.reconciliation.record_rows import (
    RowRejection,
    rejected_rows_file,
    validate_rows,
)

IMPORT_GONE = "import no longer importable"
UNREADABLE_FILE = "unreadable_file"
PROCESSING_FAILED = "processing_failed"

_logger = structlog.get_logger(__name__)


class ImportGoneError(Exception):
    """The import was cancelled, or lost its file or key, while it was being stored."""


@dataclass(frozen=True, slots=True)
class ImportDependencies:
    """Stores and keys for one worker process."""

    unit_of_work: UnitOfWorkFactory
    blob_store: IBlobStore
    cipher: IDocumentCipher
    clock: IClock


class ImportRunner:
    """One per worker process; safe to call for the same job more than once."""

    def __init__(self, dependencies: ImportDependencies) -> None:
        """Dependencies are shared by every run."""
        self._deps = dependencies

    async def run(self, job_id: UUID) -> RunResult:
        """Store the import's rows once, if it still needs storing."""
        job = await start_job(self._deps.unit_of_work, self._deps.clock, job_id)
        if job is None:
            return RunResult(RunOutcome.SKIPPED)
        try:
            await self._store(job.subject_id)
        except (ImportGoneError, InvalidImportStateError):
            await finish_job(self._deps.unit_of_work, self._deps.clock, job, error=IMPORT_GONE)
            return RunResult(RunOutcome.SKIPPED)
        except ImportFileError:
            return await self._give_up(job, UNREADABLE_FILE)
        except Exception as error:  # noqa: BLE001 - a bug must not leave an import stuck
            _logger.error("import_crashed", job_id=str(job.job_id), error=type(error).__name__)  # noqa: TRY400
            return await self._failed_attempt(job)
        await finish_job(self._deps.unit_of_work, self._deps.clock, job)
        return RunResult(RunOutcome.FINISHED)

    async def expire_unmapped(self) -> int:
        """Delete uploads left unmapped for a day; returns how many."""
        now = self._deps.clock.now()
        async with self._deps.unit_of_work() as unit:
            stale = await unit.transactions.list_unmapped_before(now - UNMAPPED_IMPORT_LIFETIME)
        expired = 0
        for candidate in stale:
            async with self._deps.unit_of_work() as unit:
                found = await unit.transactions.get_import(candidate.import_id, for_update=True)
                if found is None or not found.is_expired(now):
                    continue
                await unit.transactions.save_import(found.expired(now))
                await unit.audit.record(
                    import_event(
                        AuditAction.TRANSACTIONS_IMPORT_EXPIRED,
                        now,
                        actor_id=found.user_id,
                        import_id=found.import_id,
                    )
                )
                await unit.commit()
            await self._delete_upload(found)
            expired += 1
        return expired

    async def _store(self, import_id: UUID) -> None:
        found, data_key, table = await self._load(import_id)
        if found.processed_rows:
            await self._restart(import_id)
        sealer = RecordSealer(self._deps.cipher, data_key)
        rejections: list[RowRejection] = []
        for batch in batched(table.rows, IMPORT_BATCH_ROWS):
            verdicts = validate_rows(table.headers, batch, _mapping_of(found))
            records = [
                sealer.seal(parsed, user_id=found.user_id, import_id=import_id)
                for parsed in verdicts.accepted
            ]
            rejections.extend(verdicts.rejected)
            async with self._deps.unit_of_work() as unit:
                current = await self._importing(unit, import_id)
                await unit.transactions.add_records(records)
                await unit.transactions.save_import(
                    current.batch_stored(len(records), len(verdicts.rejected))
                )
                await unit.commit()
        await self._complete(import_id, data_key, table.headers, rejections)

    async def _load(self, import_id: UUID) -> tuple[TransactionImport, bytes, RecordTable]:
        async with self._deps.unit_of_work() as unit:
            found = await self._importing(unit, import_id)
        if found.storage_ref is None or found.wrapped_data_key is None:
            raise ImportGoneError(str(import_id))
        data_key = self._deps.cipher.unwrap(found.wrapped_data_key)
        sealed = await self._deps.blob_store.get(found.storage_ref)
        file = self._deps.cipher.decrypt(
            data_key, sealed, context=import_context(import_id, UPLOADED_FILE_PART)
        )
        return found, data_key, await asyncio.to_thread(read_record_file, file)

    async def _restart(self, import_id: UUID) -> None:
        async with self._deps.unit_of_work() as unit:
            current = await self._importing(unit, import_id)
            await unit.transactions.delete_records_of_import(import_id)
            await unit.transactions.save_import(current.restarted())
            await unit.commit()

    async def _complete(
        self,
        import_id: UUID,
        data_key: bytes,
        headers: Sequence[str],
        rejections: Sequence[RowRejection],
    ) -> None:
        sealed_rejections = None
        if rejections:
            sealed_rejections = self._deps.cipher.encrypt(
                data_key,
                rejected_rows_file(headers, rejections),
                context=import_context(import_id, REJECTED_ROWS_PART),
            )
        now = self._deps.clock.now()
        async with self._deps.unit_of_work() as unit:
            current = await self._importing(unit, import_id)
            done = current.imported(now, tuple(r.rejected for r in rejections), sealed_rejections)
            await unit.transactions.save_import(done)
            await unit.audit.record(
                import_event(
                    AuditAction.TRANSACTIONS_IMPORTED,
                    now,
                    actor_id=done.user_id,
                    import_id=import_id,
                    accepted=done.accepted_count,
                    rejected=done.rejected_count,
                )
            )
            await unit.commit()
        await self._delete_upload(current)

    async def _failed_attempt(self, job: Job) -> RunResult:
        if job.attempt_count >= MAX_JOB_ATTEMPTS:
            return await self._give_up(job, PROCESSING_FAILED)
        now = self._deps.clock.now()
        async with self._deps.unit_of_work() as unit:
            await unit.jobs.save(job.retrying(PROCESSING_FAILED))
            await unit.audit.record(
                import_event(
                    AuditAction.TRANSACTIONS_IMPORT_RETRIED,
                    now,
                    actor_id=job.user_id,
                    import_id=job.subject_id,
                    attempt=job.attempt_count,
                )
            )
            await unit.commit()
        return retry_after(job)

    async def _give_up(self, job: Job, reason: str) -> RunResult:
        now = self._deps.clock.now()
        found: TransactionImport | None = None
        async with self._deps.unit_of_work() as unit:
            await unit.jobs.save(job.failed(now, reason))
            found = await unit.transactions.get_import(job.subject_id, for_update=True)
            if found is not None and found.status is ImportStatus.IMPORTING:
                await unit.transactions.delete_records_of_import(found.import_id)
                await unit.transactions.save_import(found.failed(now, reason))
                await unit.audit.record(
                    import_event(
                        AuditAction.TRANSACTIONS_IMPORT_FAILED,
                        now,
                        actor_id=found.user_id,
                        import_id=found.import_id,
                        reason=reason,
                    )
                )
            await unit.commit()
        if found is not None:
            await self._delete_upload(found)
        return RunResult(RunOutcome.GAVE_UP)

    async def _importing(self, unit: IUnitOfWork, import_id: UUID) -> TransactionImport:
        found = await unit.transactions.get_import(import_id, for_update=True)
        if found is None or found.status is not ImportStatus.IMPORTING:
            raise ImportGoneError(str(import_id))
        return found

    async def _delete_upload(self, found: TransactionImport) -> None:
        if found.storage_ref is not None:
            await self._deps.blob_store.delete(found.storage_ref)


def _mapping_of(found: TransactionImport) -> ColumnMapping:
    if found.mapping is None:
        raise ImportGoneError(str(found.import_id))
    return found.mapping
