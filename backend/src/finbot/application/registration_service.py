"""UC-01 Register Account, plus email confirmation (UC-01 step 6, UC-02 A3.3).

UC-01 A1.3: registering an address that already has an account is refused
with a field error on ``email`` (reason ``email_taken``), so the person is told
to sign in or reset their password instead. This was a deliberate product
decision: it trades away hiding which addresses have accounts for a clearer
sign-up. reCAPTCHA and the registration rate limit slow anyone who would use
the form to check addresses, and each attempt is audited.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace
from uuid import UUID, uuid4

from finbot.application.email_link_issuer import EmailLinkIssuer
from finbot.application.password_rules import password_problems
from finbot.domain.email_address import normalize_email
from finbot.domain.enums import SELF_REGISTRABLE_ROLES, AuditAction, EmailTokenPurpose, UserRole
from finbot.domain.exceptions import (
    DuplicateEmailError,
    FieldValidationError,
    InvalidEmailLinkError,
)
from finbot.domain.models.audit import AuditEntry
from finbot.domain.models.user import User
from finbot.domain.name_policy import find_name_violations, normalize_full_name
from finbot.interfaces.clock import IClock
from finbot.interfaces.email_outbox import EmailKind, IEmailOutbox, OutboundEmail
from finbot.interfaces.password_hasher import IPasswordHasher
from finbot.interfaces.password_screen import IPasswordScreen
from finbot.interfaces.repositories.unit_of_work import UnitOfWorkFactory
from finbot.interfaces.token_service import ITokenService

NOT_SELF_REGISTRABLE = "not_self_registrable"


EMAIL_TAKEN = "email_taken"
"""Reason code: an account with this email already exists."""


@dataclass(frozen=True, slots=True)
class RegisterCommand:
    """UC-01 step 2 input."""

    full_name: str
    email: str
    password: str
    role: UserRole


class RegistrationService:
    """Creates accounts and confirms their email addresses."""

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

    async def register(self, command: RegisterCommand) -> None:
        """UC-01 main scenario and A1.3. Returns nothing either way, by design."""
        email = normalize_email(command.email)
        command = replace(command, full_name=normalize_full_name(command.full_name))
        if name_problems := find_name_violations(command.full_name):
            raise FieldValidationError("full_name", [v.value for v in name_problems])
        if command.role not in SELF_REGISTRABLE_ROLES:
            raise FieldValidationError("role", [NOT_SELF_REGISTRABLE])
        problems = await password_problems(
            self._password_screen,
            command.password,
            email=email,
            full_name=command.full_name,
        )
        if problems:
            raise FieldValidationError("password", problems)
        password_hash = await asyncio.to_thread(self._hasher.hash, command.password)
        try:
            message = await self._register(command, email, password_hash)
        except DuplicateEmailError:
            # Lost a race with a concurrent registration of the same address.
            raise FieldValidationError("email", [EMAIL_TAKEN]) from None
        await self._outbox.enqueue(message)

    async def confirm_email(self, raw_token: str) -> None:
        """Follow the emailed link: the address is now confirmed (UC-01 result)."""
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            token = await unit.email_tokens.get_by_hash(
                self._tokens.hash_opaque_token(raw_token), for_update=True
            )
            if token is None or token.purpose is not EmailTokenPurpose.VERIFY:
                raise InvalidEmailLinkError("unknown verification link")
            if not token.is_usable(now):
                raise InvalidEmailLinkError("verification link used or expired")
            user = await unit.users.get(token.user_id, for_update=True)
            if user is None:
                raise InvalidEmailLinkError("verification link has no account")
            await unit.email_tokens.consume(token.token_id, now)
            await unit.users.save(user.with_verified_email(now))
            await unit.audit.record(AuditEntry(AuditAction.EMAIL_VERIFIED, now, user.user_id))
            await unit.commit()

    async def resend_verification(self, user_id: UUID) -> None:
        """UC-02 A3.3: offer a new confirmation link; earlier links stop working."""
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            user = await unit.users.get(user_id)
            if user is None or user.is_email_verified:
                return
            link = await self._link_issuer.issue(unit, user, EmailTokenPurpose.VERIFY, now=now)
            await unit.audit.record(
                AuditEntry(AuditAction.VERIFICATION_EMAIL_SENT, now, user.user_id)
            )
            await unit.commit()
        await self._outbox.enqueue(
            OutboundEmail(EmailKind.VERIFY_EMAIL, user.email, user.full_name, link)
        )

    async def _register(
        self, command: RegisterCommand, email: str, password_hash: str
    ) -> OutboundEmail:
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            existing = await unit.users.get_by_email(email)
            if existing is not None:
                # A1.3: refuse, and keep a record of the attempt.
                await unit.audit.record(
                    AuditEntry(AuditAction.REGISTRATION_EXISTING_EMAIL, now, existing.user_id)
                )
                await unit.commit()
                raise FieldValidationError("email", [EMAIL_TAKEN])
            user = User(
                user_id=uuid4(),
                full_name=command.full_name.strip(),
                email=email,
                password_hash=password_hash,
                role=command.role,
                created_at=now,
            )
            await unit.users.add(user)
            link = await self._link_issuer.issue(unit, user, EmailTokenPurpose.VERIFY, now=now)
            await unit.audit.record(
                AuditEntry(AuditAction.ACCOUNT_REGISTERED, now, user.user_id, {"role": user.role})
            )
            await unit.commit()
            return OutboundEmail(EmailKind.VERIFY_EMAIL, user.email, user.full_name, link)
