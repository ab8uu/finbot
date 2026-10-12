"""Contract for access tokens (signed, short-lived) and opaque secrets (stored hashed)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from finbot.domain.enums import UserRole


@dataclass(frozen=True, slots=True)
class AccessTokenClaims:
    """What an access token asserts about its bearer."""

    user_id: UUID
    role: UserRole
    email_verified: bool
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class IssuedAccessToken:
    """An encoded access token and when it stops working."""

    token: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class OpaqueToken:
    """A random secret: ``raw`` goes to the user once, only ``token_hash`` is stored."""

    raw: str
    token_hash: str


class ITokenService(Protocol):
    """Issues and checks access tokens; mints and hashes opaque secrets."""

    def issue_access_token(
        self, user_id: UUID, role: UserRole, *, email_verified: bool, now: datetime
    ) -> IssuedAccessToken:
        """Sign a short-lived access token for the user."""
        ...

    def decode_access_token(self, token: str, *, now: datetime) -> AccessTokenClaims:
        """Verify signature and expiry; raise InvalidTokenError otherwise."""
        ...

    def new_opaque_token(self) -> OpaqueToken:
        """A fresh random secret for refresh tokens and email links."""
        ...

    def hash_opaque_token(self, raw: str) -> str:
        """The stored form of a secret the user presents back."""
        ...
