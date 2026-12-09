from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import jwt

from finbot.domain.enums import UserRole
from finbot.domain.exceptions import InvalidTokenError
from finbot.interfaces.token_service import AccessTokenClaims, IssuedAccessToken, OpaqueToken

ALGORITHM = "HS256"
ISSUER = "finbot"
AUDIENCE = "finbot-api"
ACCESS_TOKEN_TYPE = "access"  # noqa: S105 - a claim value, not a secret
MIN_SECRET_BYTES = 32
OPAQUE_TOKEN_BYTES = 32
_REQUIRED_CLAIMS = ("sub", "exp", "iat", "jti", "role", "email_verified", "typ")


class JwtTokenService:
    def __init__(self, secret: str, access_token_ttl: timedelta) -> None:
        if len(secret.encode("utf-8")) < MIN_SECRET_BYTES:
            raise ValueError(f"JWT secret must be at least {MIN_SECRET_BYTES} bytes")
        self._secret = secret
        self._ttl = access_token_ttl

    def issue_access_token(
        self, user_id: UUID, role: UserRole, *, email_verified: bool, now: datetime
    ) -> IssuedAccessToken:
        expires_at = now + self._ttl
        claims: dict[str, Any] = {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "sub": str(user_id),
            "iat": int(now.timestamp()),
            "exp": int(expires_at.timestamp()),
            "jti": str(uuid4()),
            "typ": ACCESS_TOKEN_TYPE,
            "role": role.value,
            "email_verified": email_verified,
        }
        token = jwt.encode(claims, self._secret, algorithm=ALGORITHM)
        return IssuedAccessToken(token=token, expires_at=expires_at)

    def decode_access_token(self, token: str, *, now: datetime) -> AccessTokenClaims:
        try:
            claims = jwt.decode(
                token,
                self._secret,
                algorithms=[ALGORITHM],
                audience=AUDIENCE,
                issuer=ISSUER,
                options={"require": list(_REQUIRED_CLAIMS), "verify_exp": False},
            )
            expires_at = datetime.fromtimestamp(int(claims["exp"]), tz=UTC)
            if claims["typ"] != ACCESS_TOKEN_TYPE or now >= expires_at:
                raise InvalidTokenError("access token expired or of the wrong type")
            return AccessTokenClaims(
                user_id=UUID(str(claims["sub"])),
                role=UserRole(str(claims["role"])),
                email_verified=bool(claims["email_verified"]),
                expires_at=expires_at,
            )
        except (jwt.PyJWTError, ValueError, KeyError) as error:
            raise InvalidTokenError("access token rejected") from error

    def new_opaque_token(self) -> OpaqueToken:
        raw = secrets.token_urlsafe(OPAQUE_TOKEN_BYTES)
        return OpaqueToken(raw=raw, token_hash=self.hash_opaque_token(raw))

    def hash_opaque_token(self, raw: str) -> str:
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()
