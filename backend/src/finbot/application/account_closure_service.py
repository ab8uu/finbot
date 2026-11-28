"""The owner deletes their own account.

Everything the account holds is removed by the same participants that apply a
consent withdrawal (documents and their files, transaction records, finding
text, tax questions, calculations and chats). The account row is then emptied
of personal details and can never sign in again; it stays only so the audit
log - which records events, never personal data - keeps a subject. Every
session ends. All of it happens in one transaction, or none of it.
"""

from __future__ import annotations

import asyncio
import secrets
from collections.abc import Sequence
from uuid import UUID

from finbot.domain.enums import AuditAction, UserRole
from finbot.domain.exceptions import (
    ConfirmationRequiredError,
    FieldValidationError,
    InvalidTokenError,
    PermissionDeniedError,
)
from finbot.domain.models.audit import AuditDetailValue, AuditEntry
from finbot.interfaces.clock import IClock
from finbot.interfaces.consent_withdrawal import IConsentWithdrawalParticipant
from finbot.interfaces.email_outbox import EmailKind, IEmailOutbox, OutboundEmail
from finbot.interfaces.password_hasher import IPasswordHasher
from finbot.interfaces.repositories.unit_of_work import UnitOfWorkFactory

REQUIRED = "required"
INCORRECT = "incorrect"


class AccountClosureService:
    """Deletes an account and everything in it, at its owner's request."""

    def __init__(
        self,
        *,
        unit_of_work: UnitOfWorkFactory,
        clock: IClock,
        hasher: IPasswordHasher,
        outbox: IEmailOutbox,
        participants: Sequence[IConsentWithdrawalParticipant] = (),
    ) -> None:
        """Participants are the same data owners consent withdrawal uses."""
        self._unit_of_work = unit_of_work
        self._clock = clock
        self._hasher = hasher
        self._outbox = outbox
        self._participants = tuple(participants)

    async def close(self, user_id: UUID, *, current_password: str, confirmed: bool) -> None:
        """Delete the account. Needs the password and an explicit confirmation."""
        if not confirmed:
            raise ConfirmationRequiredError("account deletion was not confirmed")
        if not current_password:
            raise FieldValidationError("current_password", [REQUIRED])
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            user = await unit.users.get(user_id, for_update=True)
            if user is None:
                raise InvalidTokenError("account behind this session no longer exists")
            # The platform must never lose its last way in; admins are removed by another admin.
            if user.role is UserRole.PLATFORM_ADMIN:
                raise PermissionDeniedError("administrator accounts cannot delete themselves")
            matches = await asyncio.to_thread(
                self._hasher.verify, current_password, user.password_hash
            )
            if not matches:
                raise FieldValidationError("current_password", [INCORRECT])
            details: dict[str, AuditDetailValue] = {}
            for participant in self._participants:
                details[participant.subject] = await participant.withdraw(user_id, unit, now)
            # A hash of a secret nobody holds: no password can ever match it.
            unusable = await asyncio.to_thread(self._hasher.hash, secrets.token_urlsafe(32))
            await unit.users.save(user.closed(now, unusable))
            details["sessions_ended"] = await unit.sessions.revoke_all_for_user(user_id, now)
            await unit.audit.record(AuditEntry(AuditAction.ACCOUNT_CLOSED, now, user_id, details))
            await unit.commit()
        await self._outbox.enqueue(
            OutboundEmail(EmailKind.ACCOUNT_CLOSED, user.email, user.full_name)
        )
