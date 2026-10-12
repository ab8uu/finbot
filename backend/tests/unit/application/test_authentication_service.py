"""UC-02 Log In: main scenario, A2.1, A3.3, E1.3, E2.3, E3, plus logout."""

from __future__ import annotations

from datetime import timedelta

import pytest

from finbot.domain.enums import AuditAction, LoginFailureReason
from finbot.domain.exceptions import (
    InvalidCredentialsError,
    InvalidTokenError,
    ServiceUnavailableError,
)
from tests.unit.application.conftest import LOCKOUT, PASSWORD, REFRESH_TTL, Harness

EMAIL = "areeb@example.test"
WRONG = "Wrong-Password-000"


async def _fail_login(harness: Harness, email: str = EMAIL, password: str = WRONG) -> None:
    with pytest.raises(InvalidCredentialsError):
        await harness.authentication.login(email, password)


async def test_login_returns_access_and_refresh_tokens(harness: Harness) -> None:
    await harness.register_verified()

    session = await harness.authentication.login(EMAIL, PASSWORD)

    claims = harness.authentication.authenticate(session.access_token)
    assert (claims.user_id, claims.email_verified) == (session.user.user_id, True)


async def test_login_is_case_insensitive_on_email(harness: Harness) -> None:
    await harness.register_verified()

    session = await harness.authentication.login("  AREEB@Example.test", PASSWORD)

    assert session.user.email == EMAIL


async def test_login_records_success_in_audit_log(harness: Harness) -> None:
    await harness.register_verified()

    await harness.authentication.login(EMAIL, PASSWORD)

    assert harness.store.audit_actions()[-1] == AuditAction.LOGIN_SUCCEEDED.value


async def test_refresh_session_expires_after_configured_ttl(harness: Harness) -> None:
    await harness.register_verified()

    session = await harness.authentication.login(EMAIL, PASSWORD)

    assert session.refresh_expires_at == harness.clock.now() + REFRESH_TTL


async def test_unverified_account_signs_in_with_restricted_claims(harness: Harness) -> None:
    await harness.register()

    session = await harness.authentication.login(EMAIL, PASSWORD)

    assert harness.authentication.authenticate(session.access_token).email_verified is False


async def test_wrong_password_fails_generically(harness: Harness) -> None:
    await harness.register_verified()

    await _fail_login(harness)


async def test_unknown_email_fails_with_the_same_error(harness: Harness) -> None:
    await _fail_login(harness, email="nobody@example.test")


async def test_unknown_email_still_spends_a_bcrypt_verification(harness: Harness) -> None:
    before = harness.hasher.verify_calls

    await _fail_login(harness, email="nobody@example.test")

    assert harness.hasher.verify_calls - before == 1


async def test_failed_login_audits_the_real_reason(harness: Harness) -> None:
    await _fail_login(harness, email="nobody@example.test")

    entry = harness.store.state.audit[-1]
    assert (entry.action, entry.details["reason"]) == (
        AuditAction.LOGIN_FAILED,
        LoginFailureReason.UNKNOWN_ACCOUNT,
    )


async def test_fifth_consecutive_failure_locks_the_account(harness: Harness) -> None:
    await harness.register_verified()

    for _ in range(LOCKOUT.max_consecutive_failures):
        await _fail_login(harness)

    assert harness.user_by_email(EMAIL).is_locked(harness.clock.now())


async def test_lockout_is_audited_once(harness: Harness) -> None:
    await harness.register_verified()

    for _ in range(LOCKOUT.max_consecutive_failures):
        await _fail_login(harness)

    assert harness.store.audit_actions().count(AuditAction.ACCOUNT_LOCKED.value) == 1


async def test_locked_account_refuses_the_correct_password(harness: Harness) -> None:
    await harness.register_verified()
    for _ in range(LOCKOUT.max_consecutive_failures):
        await _fail_login(harness)

    await _fail_login(harness, password=PASSWORD)


async def test_locked_account_fails_with_the_ordinary_error(harness: Harness) -> None:
    await harness.register_verified()
    for _ in range(LOCKOUT.max_consecutive_failures):
        await _fail_login(harness)

    with pytest.raises(InvalidCredentialsError) as raised:
        await harness.authentication.login(EMAIL, PASSWORD)

    assert raised.value.code == "auth.invalid_credentials"


async def test_lock_expires_after_the_lock_duration(harness: Harness) -> None:
    await harness.register_verified()
    for _ in range(LOCKOUT.max_consecutive_failures):
        await _fail_login(harness)
    harness.clock.advance(LOCKOUT.lock_duration)

    session = await harness.authentication.login(EMAIL, PASSWORD)

    assert session.user.failed_login_count == 0


async def test_success_resets_the_failure_count(harness: Harness) -> None:
    await harness.register_verified()
    await _fail_login(harness)

    await harness.authentication.login(EMAIL, PASSWORD)

    assert harness.user_by_email(EMAIL).failed_login_count == 0


async def test_database_outage_fails_login_as_unavailable(harness: Harness) -> None:
    await harness.register_verified()
    harness.store.is_unavailable = True

    with pytest.raises(ServiceUnavailableError):
        await harness.authentication.login(EMAIL, PASSWORD)


async def test_refresh_rotates_the_refresh_token(harness: Harness) -> None:
    await harness.register_verified()
    first = await harness.authentication.login(EMAIL, PASSWORD)

    renewed = await harness.authentication.refresh(first.refresh_token)

    assert renewed.refresh_token != first.refresh_token


async def test_rotated_refresh_token_cannot_be_used_again(harness: Harness) -> None:
    await harness.register_verified()
    first = await harness.authentication.login(EMAIL, PASSWORD)
    await harness.authentication.refresh(first.refresh_token)

    with pytest.raises(InvalidTokenError):
        await harness.authentication.refresh(first.refresh_token)


async def test_refresh_token_reuse_ends_every_session(harness: Harness) -> None:
    await harness.register_verified()
    first = await harness.authentication.login(EMAIL, PASSWORD)
    renewed = await harness.authentication.refresh(first.refresh_token)
    with pytest.raises(InvalidTokenError):
        await harness.authentication.refresh(first.refresh_token)

    with pytest.raises(InvalidTokenError):
        await harness.authentication.refresh(renewed.refresh_token)


async def test_refresh_token_reuse_is_audited(harness: Harness) -> None:
    await harness.register_verified()
    first = await harness.authentication.login(EMAIL, PASSWORD)
    await harness.authentication.refresh(first.refresh_token)

    with pytest.raises(InvalidTokenError):
        await harness.authentication.refresh(first.refresh_token)

    assert harness.store.audit_actions()[-1] == AuditAction.REFRESH_TOKEN_REUSED.value


async def test_expired_refresh_token_is_rejected(harness: Harness) -> None:
    await harness.register_verified()
    session = await harness.authentication.login(EMAIL, PASSWORD)
    harness.clock.advance(REFRESH_TTL)

    with pytest.raises(InvalidTokenError):
        await harness.authentication.refresh(session.refresh_token)


async def test_unknown_refresh_token_is_rejected(harness: Harness) -> None:
    with pytest.raises(InvalidTokenError):
        await harness.authentication.refresh("forged-refresh-token")


async def test_expired_access_token_is_rejected(harness: Harness) -> None:
    await harness.register_verified()
    session = await harness.authentication.login(EMAIL, PASSWORD)
    harness.clock.advance(timedelta(minutes=15))

    with pytest.raises(InvalidTokenError):
        harness.authentication.authenticate(session.access_token)


async def test_logout_revokes_the_refresh_token(harness: Harness) -> None:
    await harness.register_verified()
    session = await harness.authentication.login(EMAIL, PASSWORD)

    await harness.authentication.logout(session.refresh_token)

    with pytest.raises(InvalidTokenError):
        await harness.authentication.refresh(session.refresh_token)


async def test_logout_is_audited(harness: Harness) -> None:
    await harness.register_verified()
    session = await harness.authentication.login(EMAIL, PASSWORD)

    await harness.authentication.logout(session.refresh_token)

    assert harness.store.audit_actions()[-1] == AuditAction.LOGGED_OUT.value


async def test_logout_without_or_with_unknown_token_is_a_no_op(harness: Harness) -> None:
    await harness.authentication.logout(None)
    await harness.authentication.logout("unknown")

    assert harness.store.commits == 0
