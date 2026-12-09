from __future__ import annotations

from datetime import datetime
from uuid import UUID

from finbot.domain.enums import AuditAction
from finbot.domain.models.audit import AuditEntry
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork

CONSENT_WITHDRAWN = "consent_withdrawn"


class TaxConsentParticipant:
    subject = "tax_questions_and_calculations"

    async def count_affected(self, user_id: UUID, unit_of_work: IUnitOfWork) -> int:
        return sum(await unit_of_work.tax.count_for_user(user_id))

    async def withdraw(self, user_id: UUID, unit_of_work: IUnitOfWork, now: datetime) -> int:
        queries, calculations = await unit_of_work.tax.delete_for_user(user_id)
        if queries or calculations:
            await unit_of_work.audit.record(
                AuditEntry(
                    AuditAction.TAX_CONTENT_CLEARED,
                    now,
                    user_id,
                    {
                        "questions": queries,
                        "calculations": calculations,
                        "reason": CONSENT_WITHDRAWN,
                    },
                )
            )
        return queries + calculations
