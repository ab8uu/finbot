from __future__ import annotations

import base64
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest

from finbot.domain.enums import UserRole
from finbot.domain.exceptions import InvalidTokenError
from finbot.security.token_service import ALGORITHM, AUDIENCE, ISSUER, JwtTokenService

SECRET = "s" * 32
NOW = datetime(2026, 10, 12, 9, 0, tzinfo=UTC)
TTL = timedelta(minutes=15)


def _b64url(data: dict[str, object]) -> str:
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()


@pytest.fixture
def service() -> JwtTokenService:
    return JwtTokenService(SECRET, TTL)


def test_short_secret_is_refused() -> None:
    with pytest.raises(ValueError, match="at least 32 bytes"):
        JwtTokenService("too-short", TTL)


def test_issued_token_round_trips_its_claims(service: JwtTokenService) -> None:
    user_id = uuid4()
    issued = service.issue_access_token(
        user_id, UserRole.TAX_PROFESSIONAL, email_verified=True, now=NOW
    )

    claims = service.decode_access_token(issued.token, now=NOW)

    assert (claims.user_id, claims.role, claims.email_verified) == (
        user_id,
        UserRole.TAX_PROFESSIONAL,
        True,
    )


def test_token_expires_after_ttl(service: JwtTokenService) -> None:
    issued = service.issue_access_token(uuid4(), UserRole.CITIZEN, email_verified=True, now=NOW)

    assert issued.expires_at == NOW + TTL


def test_token_is_rejected_at_expiry(service: JwtTokenService) -> None:
    issued = service.issue_access_token(uuid4(), UserRole.CITIZEN, email_verified=True, now=NOW)

    with pytest.raises(InvalidTokenError):
        service.decode_access_token(issued.token, now=NOW + TTL)


def test_token_signed_with_another_secret_is_rejected(service: JwtTokenService) -> None:
    other = JwtTokenService("o" * 32, TTL)
    issued = other.issue_access_token(uuid4(), UserRole.CITIZEN, email_verified=True, now=NOW)

    with pytest.raises(InvalidTokenError):
        service.decode_access_token(issued.token, now=NOW)


def test_tampered_token_is_rejected(service: JwtTokenService) -> None:
    issued = service.issue_access_token(uuid4(), UserRole.CITIZEN, email_verified=False, now=NOW)

    with pytest.raises(InvalidTokenError):
        service.decode_access_token(issued.token[:-2] + "xx", now=NOW)


def test_unsigned_none_algorithm_token_is_rejected(service: JwtTokenService) -> None:
    header = _b64url({"alg": "none", "typ": "JWT"})
    payload = _b64url({"sub": str(uuid4()), "role": "PLATFORM_ADMIN", "exp": 9_999_999_999})
    forged = f"{header}.{payload}."

    with pytest.raises(InvalidTokenError):
        service.decode_access_token(forged, now=NOW)


def test_token_with_wrong_type_is_rejected(service: JwtTokenService) -> None:
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": str(uuid4()),
        "iat": int(NOW.timestamp()),
        "exp": int((NOW + TTL).timestamp()),
        "jti": "j",
        "typ": "refresh",
        "role": "CITIZEN",
        "email_verified": True,
    }
    token = jwt.encode(claims, SECRET, algorithm=ALGORITHM)

    with pytest.raises(InvalidTokenError):
        service.decode_access_token(token, now=NOW)


def test_token_missing_role_claim_is_rejected(service: JwtTokenService) -> None:
    claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": str(uuid4()), "exp": 9_999_999_999}
    token = jwt.encode(claims, SECRET, algorithm=ALGORITHM)

    with pytest.raises(InvalidTokenError):
        service.decode_access_token(token, now=NOW)


def test_garbage_is_rejected(service: JwtTokenService) -> None:
    with pytest.raises(InvalidTokenError):
        service.decode_access_token("not.a.token", now=NOW)


def test_opaque_tokens_are_unique(service: JwtTokenService) -> None:
    assert service.new_opaque_token().raw != service.new_opaque_token().raw


def test_opaque_token_hash_matches_rehash_of_raw(service: JwtTokenService) -> None:
    token = service.new_opaque_token()

    assert service.hash_opaque_token(token.raw) == token.token_hash


def test_opaque_token_hash_never_equals_raw(service: JwtTokenService) -> None:
    token = service.new_opaque_token()

    assert token.token_hash != token.raw
