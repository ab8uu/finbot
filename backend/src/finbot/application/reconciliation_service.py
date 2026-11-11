"""UC-08 steps 3 and 10, A2.11: requesting a run, and reading runs back.

A run is requested over documents and record sets the user chooses; it is
checked here, at once, against UC-08's preconditions - at least one confirmed
certificate and one finished import, all the user's own - so the user learns
of a bad choice immediately rather than from a failed run. The work itself
happens in the worker (the reconciliation graph); the owner polls the run.
Re-running with other thresholds creates a new run over the same choice, so
every earlier report stays exactly as it was (A2.11).
"""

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
    """Everything is injected; this class reads no configuration."""

    def __init__(
        self, *, unit_of_work: UnitOfWorkFactory, job_queue: IJobQueue, clock: IClock
    ) -> None:
        """Collaborators come from the composition root."""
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
        """UC-08 step 3: check the choice, record the run and queue it."""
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
        """A2.11: the same documents and record sets, with new thresholds, as a new run."""
        earlier = await self.get_run(user_id, run_id)
        return await self.request_run(user_id, earlier.document_ids, earlier.import_ids, thresholds)

    async def list_runs(self, user_id: UUID) -> Sequence[ReconciliationRun]:
        """The user's runs, newest first."""
        async with self._unit_of_work() as unit:
            return await unit.reconciliation.list_runs_for_user(user_id)

    async def get_run(self, user_id: UUID, run_id: UUID) -> ReconciliationRun:
        """One run, polled until it completes (UC-08 step 10)."""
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
    """The user's own run; anyone else's answers exactly like a missing one."""
    run = await unit.reconciliation.get_run(run_id, for_update=for_update)
    if run is None or run.user_id != user_id:
        raise RunNotFoundError("no such run for this user")
    return run


async def _check_documents(unit: IUnitOfWork, user_id: UUID, document_ids: Sequence[UUID]) -> None:
    """UC-08 precondition 2: at least one, each a confirmed document of the user's."""
    if not document_ids:
        raise FieldValidationError("document_ids", ["required"])
    for document_id in document_ids:
        document = await unit.documents.get(document_id)
        if document is None or document.user_id != user_id:
            raise FieldValidationError("document_ids", ["unknown_document"])
        if document.status is not DocumentStatus.EXTRACTED:
            raise FieldValidationError("document_ids", ["document_not_confirmed"])
        # A statement is reconciled through its imported rows, not as a document.
        if document.document_type is DocumentType.BANK_STATEMENT:
            raise FieldValidationError("document_ids", ["document_not_reconcilable"])


async def _check_imports(unit: IUnitOfWork, user_id: UUID, import_ids: Sequence[UUID]) -> None:
    """UC-08 preconditions 2-3: at least one record set, imported with a confirmed mapping."""
    if not import_ids:
        raise FieldValidationError("import_ids", ["required"])
    for import_id in import_ids:
        found = await unit.transactions.get_import(import_id)
        if found is None or found.user_id != user_id:
            raise FieldValidationError("import_ids", ["unknown_import"])
        if found.status is not ImportStatus.IMPORTED or found.wrapped_data_key is None:
            raise FieldValidationError("import_ids", ["import_not_finished"])
