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
    subject = "transaction_records"

    def __init__(self, blob_store: IBlobStore) -> None:
        self._blobs = blob_store

    async def count_affected(self, user_id: UUID, unit_of_work: IUnitOfWork) -> int:
        imports = await unit_of_work.transactions.list_with_content_for_user(user_id)
        return sum([await unit_of_work.transactions.count_records(i.import_id) for i in imports])

    async def withdraw(self, user_id: UUID, unit_of_work: IUnitOfWork, now: datetime) -> int:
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
    subject = "reconciliation_findings"

    async def count_affected(self, user_id: UUID, unit_of_work: IUnitOfWork) -> int:
        runs = await unit_of_work.reconciliation.list_runs_for_user(user_id)
        return sum([len(await unit_of_work.reconciliation.list_findings(r.run_id)) for r in runs])

    async def withdraw(self, user_id: UUID, unit_of_work: IUnitOfWork, now: datetime) -> int:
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
