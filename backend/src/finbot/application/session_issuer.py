"""Issuing a session: one short-lived access token plus one rotating refresh token.

Shared by login (UC-02) and password change (UC-03 A3.3), which revokes every
session and immediately issues a fresh one so the person changing their
password stays signed in while every other device is signed out.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import uuid4

from finbot.domain.models.credentials import RefreshSession
from finbot.domain.models.user import User
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork
from finbot.interfaces.token_service import ITokenService


@dataclass(frozen=True, slots=True)
class SessionTokens:
    """Everything the gateway needs to answer a successful sign-in."""

    user: User
    access_token: str
    access_expires_at: datetime
    refresh_token: str
    refresh_expires_at: datetime


async def issue_session(
    unit_of_work: IUnitOfWork,
    tokens: ITokenService,
    user: User,
    *,
    now: datetime,
    refresh_ttl: timedelta,
) -> SessionTokens:
    """Store a new refresh session in the caller's transaction and sign an access token."""
    secret = tokens.new_opaque_token()
    refresh_expires_at = now + refresh_ttl
    await unit_of_work.sessions.add(
        RefreshSession(
            token_id=uuid4(),
            user_id=user.user_id,
            token_hash=secret.token_hash,
            issued_at=now,
            expires_at=refresh_expires_at,
        )
    )
    access = tokens.issue_access_token(
        user.user_id, user.role, email_verified=user.is_email_verified, now=now
    )
    return SessionTokens(
        user=user,
        access_token=access.token,
        access_expires_at=access.expires_at,
        refresh_token=secret.raw,
        refresh_expires_at=refresh_expires_at,
    )
