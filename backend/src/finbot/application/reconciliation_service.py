from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID, uuid4

import structlog

from finbot.application.record_access import require_consent
from finbot.domain.enums import (
    AuditAction,
    DocumentStatus,
    DocumentType,
    ImportStatus,
    JobStatus,
    JobType,
    RunStatus,
)
from finbot.domain.exceptions import (
    FieldValidationError,
    RunNotFoundError,
    ServiceUnavailableError,
)
from finbot.domain.models.audit import run_event
from finbot.domain.models.job import Job
from finbot.domain.models.reconciliation import ReconciliationRun, Thresholds
from finbot.interfaces.clock import IClock
from finbot.interfaces.job_queue import IJobQueue
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork, UnitOfWorkFactory

_logger = structlog.get_logger(__name__)


class ReconciliationService:
    def __init__(
        self, *, unit_of_work: UnitOfWorkFactory, job_queue: IJobQueue, clock: IClock
    ) -> None:
        self._unit_of_work = unit_of_work
        self._job_queue = job_queue
        self._clock = clock

    async def request_run(
        self,
        user_id: UUID,
        document_ids: Sequence[UUID],
        import_ids: Sequence[UUID],
        thresholds: Thresholds,
    ) -> ReconciliationRun:
        now = self._clock.now()
        run = ReconciliationRun(
            run_id=uuid4(),
            user_id=user_id,
            status=RunStatus.QUEUED,
            thresholds=thresholds,
            document_ids=tuple(sorted(set(document_ids))),
            import_ids=tuple(sorted(set(import_ids))),
            requested_at=now,
        )
        job = Job(uuid4(), JobType.RECONCILIATION, run.run_id, user_id, JobStatus.QUEUED, now)
        async with self._unit_of_work() as unit:
            await require_consent(unit, user_id)
            await _check_documents(unit, user_id, run.document_ids)
            await _check_imports(unit, user_id, run.import_ids)
            await unit.reconciliation.add_run(run)
            await unit.jobs.add(job)
            await unit.audit.record(
                run_event(
                    AuditAction.RECONCILIATION_REQUESTED,
                    now,
                    actor_id=user_id,
                    run_id=run.run_id,
                    documents=len(run.document_ids),
                    imports=len(run.import_ids),
                    match_threshold=str(thresholds.match_threshold),
                    probable_threshold=str(thresholds.probable_threshold),
                    amount_tolerance=str(thresholds.amount_tolerance),
                )
            )
            await unit.commit()
        await self._schedule(job)
        return run

    async def rerun(self, user_id: UUID, run_id: UUID, thresholds: Thresholds) -> ReconciliationRun:
        earlier = await self.get_run(user_id, run_id)
        return await self.request_run(user_id, earlier.document_ids, earlier.import_ids, thresholds)

    async def list_runs(self, user_id: UUID) -> Sequence[ReconciliationRun]:
        async with self._unit_of_work() as unit:
            return await unit.reconciliation.list_runs_for_user(user_id)

    async def get_run(self, user_id: UUID, run_id: UUID) -> ReconciliationRun:
        async with self._unit_of_work() as unit:
            return await owned_run(unit, user_id, run_id)

    async def _schedule(self, job: Job) -> None:
        try:
            await self._job_queue.enqueue_reconciliation(job.job_id)
        except ServiceUnavailableError:
            _logger.warning("reconciliation_enqueue_deferred", job_id=str(job.job_id))


async def owned_run(
    unit: IUnitOfWork, user_id: UUID, run_id: UUID, *, for_update: bool = False
) -> ReconciliationRun:
    run = await unit.reconciliation.get_run(run_id, for_update=for_update)
    if run is None or run.user_id != user_id:
        raise RunNotFoundError("no such run for this user")
    return run


async def _check_documents(unit: IUnitOfWork, user_id: UUID, document_ids: Sequence[UUID]) -> None:
    if not document_ids:
        raise FieldValidationError("document_ids", ["required"])
    for document_id in document_ids:
        document = await unit.documents.get(document_id)
        if document is None or document.user_id != user_id:
            raise FieldValidationError("document_ids", ["unknown_document"])
        if document.status is not DocumentStatus.EXTRACTED:
            raise FieldValidationError("document_ids", ["document_not_confirmed"])
        if document.document_type is DocumentType.BANK_STATEMENT:
            raise FieldValidationError("document_ids", ["document_not_reconcilable"])


async def _check_imports(unit: IUnitOfWork, user_id: UUID, import_ids: Sequence[UUID]) -> None:
    if not import_ids:
        raise FieldValidationError("import_ids", ["required"])
    for import_id in import_ids:
        found = await unit.transactions.get_import(import_id)
        if found is None or found.user_id != user_id:
            raise FieldValidationError("import_ids", ["unknown_import"])
        if found.status is not ImportStatus.IMPORTED or found.wrapped_data_key is None:
            raise FieldValidationError("import_ids", ["import_not_finished"])
