"""UC-03 main scenario and A3.3: view and edit profile details, change password.

Editing "contact details" means changing the email address (agreed decision,
docs/decisions.md). A new address is unconfirmed until its owner follows the
new link, and the old address is told - so a hijacked session cannot quietly
move an account to an attacker's inbox. Both email and password changes
require the current password for the same reason.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from finbot.application.email_link_issuer import EmailLinkIssuer
from finbot.application.password_rules import password_problems
from finbot.application.session_issuer import SessionTokens, issue_session
from finbot.domain.email_address import normalize_email
from finbot.domain.enums import AuditAction, EmailTokenPurpose
from finbot.domain.exceptions import FieldValidationError, InvalidTokenError
from finbot.domain.models.audit import AuditEntry
from finbot.domain.models.user import User
from finbot.domain.name_policy import find_name_violations, normalize_full_name
from finbot.interfaces.clock import IClock
from finbot.interfaces.email_outbox import EmailKind, IEmailOutbox, OutboundEmail
from finbot.interfaces.password_hasher import IPasswordHasher
from finbot.interfaces.password_screen import IPasswordScreen
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork, UnitOfWorkFactory
from finbot.interfaces.token_service import ITokenService

INCORRECT = "incorrect"
REQUIRED = "required"
UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class ProfileUpdate:
    """UC-03 step 3. ``None`` means "leave unchanged"."""

    full_name: str | None = None
    email: str | None = None
    current_password: str | None = None


class ProfileService:
    """Reads and changes a user's own account details."""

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
        refresh_ttl: timedelta,
    ) -> None:
        """Everything is injected; this class reads no configuration."""
        self._unit_of_work = unit_of_work
        self._hasher = hasher
        self._password_screen = password_screen
        self._tokens = tokens
        self._outbox = outbox
        self._clock = clock
        self._link_issuer = link_issuer
        self._refresh_ttl = refresh_ttl

    async def get_profile(self, user_id: UUID) -> User:
        """UC-03 step 2: current details and consent state."""
        async with self._unit_of_work() as unit:
            return await _require_user(unit, user_id)

    async def update_profile(self, user_id: UUID, update: ProfileUpdate) -> User:
        """UC-03 steps 3-6. Applies all requested changes in one transaction, or none."""
        now = self._clock.now()
        emails: list[OutboundEmail] = []
        async with self._unit_of_work() as unit:
            user = await _require_user(unit, user_id, for_update=True)
            updated = user
            changed: list[str] = []
            new_name = (
                normalize_full_name(update.full_name) if update.full_name is not None else None
            )
            if new_name is not None and (name_problems := find_name_violations(new_name)):
                raise FieldValidationError("full_name", [v.value for v in name_problems])
            if new_name is not None and new_name != user.full_name:
                updated = updated.with_full_name(new_name)
                changed.append("full_name")
            new_email = normalize_email(update.email) if update.email is not None else None
            if new_email is not None and new_email != user.email:
                await self._check_current_password(user, update.current_password)
                if await unit.users.get_by_email(new_email) is not None:
                    raise FieldValidationError("email", [UNAVAILABLE])
                updated = updated.with_new_email(new_email)
                link = await self._link_issuer.issue(
                    unit, updated, EmailTokenPurpose.VERIFY, now=now
                )
                emails = [
                    OutboundEmail(EmailKind.VERIFY_EMAIL, new_email, updated.full_name, link),
                    OutboundEmail(EmailKind.EMAIL_CHANGED_NOTICE, user.email, user.full_name),
                ]
                changed.append("email")
            if not changed:
                return user
            await unit.users.save(updated)
            action = (
                AuditAction.EMAIL_CHANGED if "email" in changed else AuditAction.PROFILE_UPDATED
            )
            await unit.audit.record(AuditEntry(action, now, user_id, {"changed_fields": changed}))
            await unit.commit()
        for message in emails:
            await self._outbox.enqueue(message)
        return updated

    async def change_password(
        self, user_id: UUID, current_password: str, new_password: str
    ) -> SessionTokens:
        """UC-03 A3.3: every session ends; the caller gets a fresh one and stays signed in."""
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            user = await _require_user(unit, user_id, for_update=True)
            await self._check_current_password(user, current_password)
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
            await unit.users.save(updated)
            await unit.sessions.revoke_all_for_user(user_id, now)
            session = await issue_session(
                unit, self._tokens, updated, now=now, refresh_ttl=self._refresh_ttl
            )
            await unit.audit.record(AuditEntry(AuditAction.PASSWORD_CHANGED, now, user_id))
            await unit.commit()
        await self._outbox.enqueue(
            OutboundEmail(EmailKind.PASSWORD_CHANGED, updated.email, updated.full_name)
        )
        return session

    async def active_session_count(self, user_id: UUID) -> int:
        """How many browsers are signed in to this account right now, this one included."""
        async with self._unit_of_work() as unit:
            await _require_user(unit, user_id)
            return await unit.sessions.count_active_for_user(user_id, self._clock.now())

    async def sign_out_other_devices(self, user_id: UUID) -> tuple[SessionTokens, int]:
        """End every session but a fresh one for the caller; return it and how many ended.

        Only this browser stays signed in.
        """
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            user = await _require_user(unit, user_id, for_update=True)
            ended = await unit.sessions.revoke_all_for_user(user_id, now)
            session = await issue_session(
                unit, self._tokens, user, now=now, refresh_ttl=self._refresh_ttl
            )
            others = max(ended - 1, 0)
            await unit.audit.record(
                AuditEntry(AuditAction.OTHER_SESSIONS_ENDED, now, user_id, {"ended": others})
            )
            await unit.commit()
        return session, others

    async def _check_current_password(self, user: User, current_password: str | None) -> None:
        if not current_password:
            raise FieldValidationError("current_password", [REQUIRED])
        matches = await asyncio.to_thread(self._hasher.verify, current_password, user.password_hash)
        if not matches:
            raise FieldValidationError("current_password", [INCORRECT])


async def _require_user(unit: IUnitOfWork, user_id: UUID, *, for_update: bool = False) -> User:
    """The account behind a valid token can only be missing if it no longer exists."""
    user = await unit.users.get(user_id, for_update=for_update)
    if user is None:
        raise InvalidTokenError("account behind this session no longer exists")
    return user
