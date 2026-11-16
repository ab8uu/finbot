"""UC-02 Log In: sign-in, lockout, session refresh and sign-out.

Three outcomes - unknown email, wrong password, locked account - raise one and
the same ``InvalidCredentialsError`` (UC-02 E1.3 and its usability quality), and
every one of them spends a bcrypt verification, so neither the message nor the
response time reveals which accounts exist. The real reason goes only to the
audit log.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import NoReturn

from finbot.application.session_issuer import SessionTokens, issue_session
from finbot.domain.email_address import normalize_email
from finbot.domain.enums import AuditAction, LoginFailureReason
from finbot.domain.exceptions import InvalidCredentialsError, InvalidTokenError
from finbot.domain.models.audit import AuditEntry
from finbot.domain.models.user import LockoutPolicy, User
from finbot.interfaces.clock import IClock
from finbot.interfaces.password_hasher import IPasswordHasher
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork, UnitOfWorkFactory
from finbot.interfaces.token_service import AccessTokenClaims, ITokenService

# Verified against when the email is unknown, so that path costs the same bcrypt time.
_TIMING_EQUALISER_PASSWORD = "finbot-timing-equaliser-not-a-real-password"  # noqa: S105


class AuthenticationService:
    """Issues, refreshes and ends sessions."""

    def __init__(
        self,
        *,
        unit_of_work: UnitOfWorkFactory,
        hasher: IPasswordHasher,
        tokens: ITokenService,
        clock: IClock,
        lockout: LockoutPolicy,
        refresh_ttl: timedelta,
    ) -> None:
        """Hashes the timing-equaliser once, at construction, not per request."""
        self._unit_of_work = unit_of_work
        self._hasher = hasher
        self._tokens = tokens
        self._clock = clock
        self._lockout = lockout
        self._refresh_ttl = refresh_ttl
        self._equaliser_hash = hasher.hash(_TIMING_EQUALISER_PASSWORD)

    async def login(self, email: str, password: str) -> SessionTokens:
        """UC-02 steps 2-5, A3.3 (unverified accounts still sign in) and E1.3."""
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            user = await unit.users.get_by_email(normalize_email(email), for_update=True)
            reason = await self._failure_reason(unit, user, password)
            if reason is not None or user is None:
                await self._fail(unit, user, reason or LoginFailureReason.UNKNOWN_ACCOUNT)
            signed_in = user.after_successful_login()
            await unit.users.save(signed_in)
            session = await issue_session(
                unit, self._tokens, signed_in, now=now, refresh_ttl=self._refresh_ttl
            )
            await unit.audit.record(AuditEntry(AuditAction.LOGIN_SUCCEEDED, now, signed_in.user_id))
            await unit.commit()
            return session

    async def refresh(self, raw_refresh_token: str) -> SessionTokens:
        """UC-02 A2.1: rotate the refresh token. Reusing a rotated token ends every session.

        A refresh token that was already rotated can only be presented again if it
        was copied, so its reuse is treated as theft: all of the user's sessions end.
        """
        now = self._clock.now()
        token_hash = self._tokens.hash_opaque_token(raw_refresh_token)
        async with self._unit_of_work() as unit:
            session = await unit.sessions.get_by_hash(token_hash, for_update=True)
            if session is None:
                raise InvalidTokenError("unknown refresh token")
            if session.revoked_at is not None:
                await unit.sessions.revoke_all_for_user(session.user_id, now)
                await unit.audit.record(
                    AuditEntry(AuditAction.REFRESH_TOKEN_REUSED, now, session.user_id)
                )
                await unit.commit()
                raise InvalidTokenError("refresh token reused")
            user = await unit.users.get(session.user_id)
            if user is None or not session.is_active(now):
                raise InvalidTokenError("refresh token expired")
            if user.is_suspended:
                raise InvalidTokenError("account suspended")
            await unit.sessions.revoke(session.token_id, now)
            renewed = await issue_session(
                unit, self._tokens, user, now=now, refresh_ttl=self._refresh_ttl
            )
            await unit.commit()
            return renewed

    async def logout(self, raw_refresh_token: str | None) -> None:
        """End the presented session. Idempotent: an unknown token is simply ignored."""
        if not raw_refresh_token:
            return
        now = self._clock.now()
        token_hash = self._tokens.hash_opaque_token(raw_refresh_token)
        async with self._unit_of_work() as unit:
            session = await unit.sessions.get_by_hash(token_hash, for_update=True)
            if session is None or not session.is_active(now):
                return
            await unit.sessions.revoke(session.token_id, now)
            await unit.audit.record(AuditEntry(AuditAction.LOGGED_OUT, now, session.user_id))
            await unit.commit()

    def authenticate(self, access_token: str) -> AccessTokenClaims:
        """UC-02 E3: an expired or invalid access token is rejected."""
        return self._tokens.decode_access_token(access_token, now=self._clock.now())

    async def _verify(self, password: str, password_hash: str) -> bool:
        # bcrypt is CPU-bound by design; keep it off the event loop.
        return await asyncio.to_thread(self._hasher.verify, password, password_hash)

    async def _failure_reason(
        self, unit: IUnitOfWork, user: User | None, password: str
    ) -> LoginFailureReason | None:
        """Why this attempt fails, or None. Every branch spends one bcrypt verification."""
        now = self._clock.now()
        if user is None:
            await self._verify(password, self._equaliser_hash)
            return LoginFailureReason.UNKNOWN_ACCOUNT
        if user.is_suspended:
            await self._verify(password, user.password_hash)
            return LoginFailureReason.ACCOUNT_SUSPENDED
        if user.is_locked(now):
            await self._verify(password, user.password_hash)
            return LoginFailureReason.ACCOUNT_LOCKED
        if await self._verify(password, user.password_hash):
            return None
        updated = user.after_failed_login(now, self._lockout)
        await unit.users.save(updated)
        if updated.locked_until is not None:
            await unit.audit.record(
                AuditEntry(
                    AuditAction.ACCOUNT_LOCKED,
                    now,
                    user.user_id,
                    {"locked_until": updated.locked_until.isoformat()},
                )
            )
        return LoginFailureReason.WRONG_PASSWORD

    async def _fail(
        self, unit: IUnitOfWork, user: User | None, reason: LoginFailureReason
    ) -> NoReturn:
        """Audit the real reason, commit it, then raise the one generic failure."""
        actor = user.user_id if user is not None else None
        await unit.audit.record(
            AuditEntry(AuditAction.LOGIN_FAILED, self._clock.now(), actor, {"reason": reason})
        )
        await unit.commit()
        raise InvalidCredentialsError("sign-in failed")
