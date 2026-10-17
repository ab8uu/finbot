"""What the reconciliation nodes need, injected once by the composition root."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from finbot.domain.enums import AuditAction
from finbot.domain.models.audit import run_event
from finbot.domain.models.reconciliation import ReconciliationRun
from finbot.interfaces.clock import IClock
from finbot.interfaces.document_cipher import IDocumentCipher
from finbot.interfaces.embedding_service import IEmbeddingService
from finbot.interfaces.pii_masker import IPiiMasker
from finbot.interfaces.repositories.unit_of_work import UnitOfWorkFactory


class RunGoneError(Exception):
    """The run finished or was stopped (consent withdrawn) while the worker had it."""


class RunInputsGoneError(Exception):
    """A document or import the run covers is no longer usable (discarded, withdrawn)."""


@dataclass(frozen=True, slots=True)
class ReconciliationDependencies:
    """Stores, keys and models for one worker process."""

    unit_of_work: UnitOfWorkFactory
    cipher: IDocumentCipher
    masker: IPiiMasker
    embeddings: IEmbeddingService
    clock: IClock

    async def start_run(self, run_id: UUID) -> ReconciliationRun:
        """Move the run to Running and audit it, committed, so the owner's poll shows it."""
        now = self.clock.now()
        async with self.unit_of_work() as unit:
            run = await unit.reconciliation.get_run(run_id, for_update=True)
            if run is None or run.is_finished:
                raise RunGoneError(str(run_id))
            started = run.started(now)
            await unit.reconciliation.save_run(started)
            await unit.audit.record(
                run_event(
                    AuditAction.RECONCILIATION_STARTED, now, actor_id=run.user_id, run_id=run_id
                )
            )
            await unit.commit()
            return started
