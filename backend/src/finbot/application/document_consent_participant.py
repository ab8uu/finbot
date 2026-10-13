"""UC-03 A2.3 for documents: withdrawing consent discards every document.

Each document goes to Discarded exactly as an owner's discard does: the row
and its audit trail stay, the wrapped key and extracted fields go, and any
queued or running ingestion is cancelled. The encrypted files are deleted
too; even if a deletion fails, the content is already unrecoverable once its
key is gone. Re-granting consent restores nothing (brief section 7).
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from finbot.application.document_service import destroy_parts
from finbot.domain.enums import AuditAction
from finbot.domain.models.audit import document_event
from finbot.domain.models.job import CANCELLED_BY_CONSENT_WITHDRAWAL
from finbot.interfaces.blob_store import IBlobStore
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork

CONSENT_WITHDRAWN = "consent_withdrawn"


class DocumentConsentParticipant:
    """Registered with ``ConsentService`` at the composition root."""

    subject = "documents"

    def __init__(self, blob_store: IBlobStore) -> None:
        """The blob store holds the encrypted files to destroy."""
        self._blobs = blob_store

    async def count_affected(self, user_id: UUID, unit_of_work: IUnitOfWork) -> int:
        """Documents withdrawal would discard - shown before the user confirms."""
        return len(await unit_of_work.documents.list_undiscarded_for_user(user_id))

    async def withdraw(self, user_id: UUID, unit_of_work: IUnitOfWork, now: datetime) -> int:
        """Discard every document and cancel pending ingestion, inside the caller's transaction."""
        documents = await unit_of_work.documents.list_undiscarded_for_user(user_id, for_update=True)
        for job in await unit_of_work.jobs.list_unfinished_for_user(user_id):
            await unit_of_work.jobs.save(job.failed(now, CANCELLED_BY_CONSENT_WITHDRAWAL))
        for document in documents:
            await unit_of_work.documents.save(document.discarded(now))
            await unit_of_work.documents.delete_fields(document.document_id)
            await unit_of_work.audit.record(
                document_event(
                    AuditAction.DOCUMENT_DISCARDED,
                    now,
                    actor_id=user_id,
                    document_id=document.document_id,
                    reason=CONSENT_WITHDRAWN,
                )
            )
            if document.storage_ref is not None:
                await destroy_parts(self._blobs, document.storage_ref)
        return len(documents)
