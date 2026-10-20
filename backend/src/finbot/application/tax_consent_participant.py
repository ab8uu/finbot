"""UC-03 A2.3 for M5 data: withdrawing consent deletes the user's tax questions and calculations.

A question holds the user's own words (masked) and the answers they were
given; a calculation holds their income. Both are user content with no audit
value of their own, so they are deleted outright, with their citations and
verification results. The audit trail keeps every decision as ids and codes,
and the retrieved evidence - public law, not user data - stays. Queued
question and calculation jobs are cancelled with every other job of the user
by the documents participant. Re-granting consent restores nothing.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from finbot.domain.enums import AuditAction
from finbot.domain.models.audit import AuditEntry
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork

CONSENT_WITHDRAWN = "consent_withdrawn"


class TaxConsentParticipant:
    """Deletes every tax question and calculation of the user."""

    subject = "tax_questions_and_calculations"

    async def count_affected(self, user_id: UUID, unit_of_work: IUnitOfWork) -> int:
        """Questions and calculations withdrawal would delete."""
        return sum(await unit_of_work.tax.count_for_user(user_id))

    async def withdraw(self, user_id: UUID, unit_of_work: IUnitOfWork, now: datetime) -> int:
        """Delete them all, inside the withdrawal's own transaction."""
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
