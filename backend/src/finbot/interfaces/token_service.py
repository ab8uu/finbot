from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from finbot.domain.enums import UserRole


@dataclass(frozen=True, slots=True)
class AccessTokenClaims:
    user_id: UUID
    role: UserRole
    email_verified: bool
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class IssuedAccessToken:
    token: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class OpaqueToken:
    raw: str
    token_hash: str


class ITokenService(Protocol):
    def issue_access_token(
        self, user_id: UUID, role: UserRole, *, email_verified: bool, now: datetime
    ) -> IssuedAccessToken: ...

    def decode_access_token(self, token: str, *, now: datetime) -> AccessTokenClaims: ...

    def new_opaque_token(self) -> OpaqueToken: ...

    def hash_opaque_token(self, raw: str) -> str: ...
