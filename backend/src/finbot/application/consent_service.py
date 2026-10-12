"""UC-03 A1.3 and A2.3: grant and withdraw consent to process financial documents.

Withdrawal is shown before it happens and only applied once the user confirms
(E2.3). Its effects on later milestones' data are delegated to registered
participants (documents in M2, transactions in M3, tax queries in M5), each
applied inside the same transaction as clearing consent - all or nothing.
Re-granting restores nothing; processing simply resumes for new material.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from finbot.domain.enums import AuditAction
from finbot.domain.exceptions import ConfirmationRequiredError, InvalidTokenError
from finbot.domain.models.audit import AuditDetailValue, AuditEntry
from finbot.domain.models.user import User
from finbot.interfaces.clock import IClock
from finbot.interfaces.consent_withdrawal import IConsentWithdrawalParticipant
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork, UnitOfWorkFactory


class WithdrawalConsequence(StrEnum):
    """UC-03 A2.3 (a)-(f) plus the re-grant rule, as stable codes the UI renders."""

    NEW_UPLOADS_AND_IMPORTS_BLOCKED = "new_uploads_and_imports_blocked"
    QUEUED_JOBS_CANCELLED = "queued_jobs_cancelled"
    DOCUMENTS_DISCARDED = "documents_discarded"
    TRANSACTION_RECORDS_DELETED = "transaction_records_deleted"
    FINDING_TEXT_CLEARED = "finding_text_cleared"
    TAX_QUESTION_TEXT_CLEARED = "tax_question_text_cleared"
    AUDIT_LOG_UNCHANGED = "audit_log_unchanged"
    REGRANT_DOES_NOT_RESTORE = "regrant_does_not_restore"


@dataclass(frozen=True, slots=True)
class WithdrawalImpact:
    """What withdrawal would do, shown before the user confirms (UC-03 quality)."""

    consequences: tuple[WithdrawalConsequence, ...]
    affected_records: dict[str, int]


class ConsentService:
    """Records and withdraws processing consent."""

    def __init__(
        self,
        *,
        unit_of_work: UnitOfWorkFactory,
        clock: IClock,
        participants: Sequence[IConsentWithdrawalParticipant] = (),
    ) -> None:
        """Participants are registered at the composition root, one per data owner."""
        self._unit_of_work = unit_of_work
        self._clock = clock
        self._participants = tuple(participants)

    async def grant(self, user_id: UUID) -> User:
        """A1.3: record consent. Granting twice keeps the original time."""
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            user = await _require_user(unit, user_id)
            if user.has_consent:
                return user
            granted = user.with_consent(now)
            await unit.users.save(granted)
            await unit.audit.record(AuditEntry(AuditAction.CONSENT_GRANTED, now, user_id))
            await unit.commit()
            return granted

    async def describe_withdrawal(self, user_id: UUID) -> WithdrawalImpact:
        """Everything withdrawal would change, so the dialogue can state it first."""
        async with self._unit_of_work() as unit:
            await _require_user(unit, user_id)
            counts = {
                participant.subject: await participant.count_affected(user_id, unit)
                for participant in self._participants
            }
        return WithdrawalImpact(tuple(WithdrawalConsequence), counts)

    async def withdraw(self, user_id: UUID, *, consequences_confirmed: bool) -> User:
        """A2.3: apply withdrawal only after explicit confirmation (E2.3)."""
        if not consequences_confirmed:
            raise ConfirmationRequiredError("withdrawal consequences were not confirmed")
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            user = await _require_user(unit, user_id, for_update=True)
            if not user.has_consent:
                return user
            details: dict[str, AuditDetailValue] = {}
            for participant in self._participants:
                details[participant.subject] = await participant.withdraw(user_id, unit, now)
            withdrawn = user.without_consent()
            await unit.users.save(withdrawn)
            await unit.audit.record(
                AuditEntry(AuditAction.CONSENT_WITHDRAWN, now, user_id, details)
            )
            await unit.commit()
            return withdrawn


async def _require_user(unit: IUnitOfWork, user_id: UUID, *, for_update: bool = False) -> User:
    user = await unit.users.get(user_id, for_update=for_update)
    if user is None:
        raise InvalidTokenError("account behind this session no longer exists")
    return user
