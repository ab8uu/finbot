"""UC-03 A2.3 for M3 data: what withdrawing consent does to imports, records and runs.

Brief section 7, applied inside the withdrawal's own transaction:

* transaction records are deleted outright - they are user content with no
  audit value of their own - while each import row keeps its filename and
  row counts, and loses its key, its uploaded file and its rejected rows;
* reconciliation runs, match results and findings are kept as the record of
  what was run, but every finding's explanation, evidence, stated reason and
  case summary are cleared; a run still queued or running is stopped.

Queued import and reconciliation jobs are cancelled with every other job of
the user by the documents participant. Re-granting consent restores nothing.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from finbot.domain.enums import AuditAction
from finbot.domain.models.audit import AuditEntry, import_event, run_event
from finbot.domain.models.reconciliation import CANCELLED_BY_CONSENT_WITHDRAWAL
from finbot.interfaces.blob_store import IBlobStore
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork

CONSENT_WITHDRAWN = "consent_withdrawn"


class TransactionConsentParticipant:
    """Deletes the user's records and destroys every import's key."""

    subject = "transaction_records"

    def __init__(self, blob_store: IBlobStore) -> None:
        """The blob store holds uploads still waiting for a mapping."""
        self._blobs = blob_store

    async def count_affected(self, user_id: UUID, unit_of_work: IUnitOfWork) -> int:
        """Records withdrawal would delete - shown before the user confirms."""
        imports = await unit_of_work.transactions.list_with_content_for_user(user_id)
        return sum([await unit_of_work.transactions.count_records(i.import_id) for i in imports])

    async def withdraw(self, user_id: UUID, unit_of_work: IUnitOfWork, now: datetime) -> int:
        """Delete every record; keep each import's filename and counts, destroy the rest."""
        imports = await unit_of_work.transactions.list_with_content_for_user(
            user_id, for_update=True
        )
        deleted = await unit_of_work.transactions.delete_records_for_user(user_id)
        for found in imports:
            await unit_of_work.transactions.save_import(found.content_destroyed(now))
            await unit_of_work.audit.record(
                import_event(
                    AuditAction.TRANSACTIONS_DELETED,
                    now,
                    actor_id=user_id,
                    import_id=found.import_id,
                    reason=CONSENT_WITHDRAWN,
                )
            )
            if found.storage_ref is not None:
                await self._blobs.delete(found.storage_ref)
        return deleted


class FindingConsentParticipant:
    """Stops unfinished runs and clears every finding's content."""

    subject = "reconciliation_findings"

    async def count_affected(self, user_id: UUID, unit_of_work: IUnitOfWork) -> int:
        """Findings whose explanations and evidence withdrawal would clear."""
        runs = await unit_of_work.reconciliation.list_runs_for_user(user_id)
        return sum([len(await unit_of_work.reconciliation.list_findings(r.run_id)) for r in runs])

    async def withdraw(self, user_id: UUID, unit_of_work: IUnitOfWork, now: datetime) -> int:
        """The statistical record of each run stays; its content does not."""
        repository = unit_of_work.reconciliation
        for run in await repository.list_unfinished_runs_for_user(user_id, for_update=True):
            await repository.save_run(run.failed(now, CANCELLED_BY_CONSENT_WITHDRAWAL))
            await unit_of_work.audit.record(
                run_event(
                    AuditAction.RECONCILIATION_FAILED,
                    now,
                    actor_id=user_id,
                    run_id=run.run_id,
                    reason=CONSENT_WITHDRAWN,
                )
            )
        cleared = await repository.clear_content_for_user(user_id)
        if cleared:
            await unit_of_work.audit.record(
                AuditEntry(
                    AuditAction.RECONCILIATION_CONTENT_CLEARED,
                    now,
                    user_id,
                    {"findings": cleared, "reason": CONSENT_WITHDRAWN},
                )
            )
        return cleared
