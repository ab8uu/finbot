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
    consequences: tuple[WithdrawalConsequence, ...]
    affected_records: dict[str, int]


class ConsentService:
    def __init__(
        self,
        *,
        unit_of_work: UnitOfWorkFactory,
        clock: IClock,
        participants: Sequence[IConsentWithdrawalParticipant] = (),
    ) -> None:
        self._unit_of_work = unit_of_work
        self._clock = clock
        self._participants = tuple(participants)

    async def grant(self, user_id: UUID) -> User:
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
        async with self._unit_of_work() as unit:
            await _require_user(unit, user_id)
            counts = {
                participant.subject: await participant.count_affected(user_id, unit)
                for participant in self._participants
            }
        return WithdrawalImpact(tuple(WithdrawalConsequence), counts)

    async def withdraw(self, user_id: UUID, *, consequences_confirmed: bool) -> User:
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
