"""UC-02 A1.2: forgotten password - request a time-limited link, then set a new password.

The request always answers the same way whether or not the address exists.
Completing a reset signs out every session (the old password may have leaked)
and confirms the email address, because following the link proves control of it.
"""

from __future__ import annotations

import asyncio

from finbot.application.email_link_issuer import EmailLinkIssuer
from finbot.application.password_rules import password_problems
from finbot.domain.email_address import normalize_email
from finbot.domain.enums import AuditAction, EmailTokenPurpose
from finbot.domain.exceptions import FieldValidationError, InvalidEmailLinkError
from finbot.domain.models.audit import AuditEntry
from finbot.interfaces.clock import IClock
from finbot.interfaces.email_outbox import EmailKind, IEmailOutbox, OutboundEmail
from finbot.interfaces.password_hasher import IPasswordHasher
from finbot.interfaces.password_screen import IPasswordScreen
from finbot.interfaces.repositories.unit_of_work import UnitOfWorkFactory
from finbot.interfaces.token_service import ITokenService


class PasswordResetService:
    """Issues reset links and applies resets."""

    def __init__(
        self,
        *,
        unit_of_work: UnitOfWorkFactory,
        hasher: IPasswordHasher,
        password_screen: IPasswordScreen,
        tokens: ITokenService,
        outbox: IEmailOutbox,
        clock: IClock,
        link_issuer: EmailLinkIssuer,
    ) -> None:
        """Everything is injected; this class reads no configuration."""
        self._unit_of_work = unit_of_work
        self._hasher = hasher
        self._password_screen = password_screen
        self._tokens = tokens
        self._outbox = outbox
        self._clock = clock
        self._link_issuer = link_issuer

    async def request_reset(self, email: str) -> None:
        """Email a reset link if the account exists; answer identically if it does not."""
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            user = await unit.users.get_by_email(normalize_email(email))
            if user is None:
                return
            link = await self._link_issuer.issue(unit, user, EmailTokenPurpose.RESET, now=now)
            await unit.audit.record(
                AuditEntry(AuditAction.PASSWORD_RESET_REQUESTED, now, user.user_id)
            )
            await unit.commit()
        await self._outbox.enqueue(
            OutboundEmail(EmailKind.PASSWORD_RESET, user.email, user.full_name, link)
        )

    async def reset_password(self, raw_token: str, new_password: str) -> None:
        """Apply a new password from a valid link; every existing session ends."""
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            token = await unit.email_tokens.get_by_hash(
                self._tokens.hash_opaque_token(raw_token), for_update=True
            )
            if token is None or token.purpose is not EmailTokenPurpose.RESET:
                raise InvalidEmailLinkError("unknown reset link")
            if not token.is_usable(now):
                raise InvalidEmailLinkError("reset link used or expired")
            user = await unit.users.get(token.user_id, for_update=True)
            if user is None:
                raise InvalidEmailLinkError("reset link has no account")
            problems = await password_problems(
                self._password_screen,
                new_password,
                email=user.email,
                full_name=user.full_name,
            )
            if problems:
                raise FieldValidationError("new_password", problems)
            password_hash = await asyncio.to_thread(self._hasher.hash, new_password)
            updated = user.with_password(password_hash)
            if not updated.is_email_verified:
                updated = updated.with_verified_email(now)
            await unit.users.save(updated)
            await unit.email_tokens.consume(token.token_id, now)
            await unit.email_tokens.consume_unused_for_user(
                user.user_id, EmailTokenPurpose.RESET, now
            )
            await unit.sessions.revoke_all_for_user(user.user_id, now)
            await unit.audit.record(
                AuditEntry(AuditAction.PASSWORD_RESET_COMPLETED, now, user.user_id)
            )
            await unit.commit()
        await self._outbox.enqueue(
            OutboundEmail(EmailKind.PASSWORD_CHANGED, user.email, user.full_name)
        )
