"""UC-02 A1.2: forgotten password."""

from __future__ import annotations

from datetime import timedelta

import pytest

from finbot.domain.enums import AuditAction
from finbot.domain.exceptions import (
    FieldValidationError,
    InvalidCredentialsError,
    InvalidEmailLinkError,
    InvalidTokenError,
)
from finbot.interfaces.email_outbox import EmailKind
from tests.unit.application.conftest import NEW_PASSWORD, PASSWORD, Harness

EMAIL = "areeb@example.test"


async def _request_and_get_token(harness: Harness, email: str = EMAIL) -> str:
    await harness.password_reset.request_reset(email)
    return harness.outbox.token_in_last(EmailKind.PASSWORD_RESET)


async def test_request_emails_a_reset_link(harness: Harness) -> None:
    await harness.register_verified()

    token = await _request_and_get_token(harness)

    assert token


async def test_request_for_unknown_email_sends_nothing(harness: Harness) -> None:
    await harness.password_reset.request_reset("nobody@example.test")

    assert harness.outbox.messages == []


async def test_reset_sets_the_new_password(harness: Harness) -> None:
    await harness.register_verified()
    token = await _request_and_get_token(harness)

    await harness.password_reset.reset_password(token, NEW_PASSWORD)

    session = await harness.authentication.login(EMAIL, NEW_PASSWORD)
    assert session.user.email == EMAIL


async def test_reset_ends_every_existing_session(harness: Harness) -> None:
    await harness.register_verified()
    session = await harness.authentication.login(EMAIL, PASSWORD)
    token = await _request_and_get_token(harness)

    await harness.password_reset.reset_password(token, NEW_PASSWORD)

    with pytest.raises(InvalidTokenError):
        await harness.authentication.refresh(session.refresh_token)


async def test_reset_confirms_an_unverified_email(harness: Harness) -> None:
    await harness.register()
    token = await _request_and_get_token(harness)

    await harness.password_reset.reset_password(token, NEW_PASSWORD)

    assert harness.user_by_email(EMAIL).is_email_verified


async def test_reset_sends_a_password_changed_notice(harness: Harness) -> None:
    await harness.register_verified()
    token = await _request_and_get_token(harness)

    await harness.password_reset.reset_password(token, NEW_PASSWORD)

    assert harness.outbox.messages[-1].kind is EmailKind.PASSWORD_CHANGED


async def test_reset_is_audited(harness: Harness) -> None:
    await harness.register_verified()
    token = await _request_and_get_token(harness)

    await harness.password_reset.reset_password(token, NEW_PASSWORD)

    assert harness.store.audit_actions()[-1] == AuditAction.PASSWORD_RESET_COMPLETED.value


async def test_reset_link_works_only_once(harness: Harness) -> None:
    await harness.register_verified()
    token = await _request_and_get_token(harness)
    await harness.password_reset.reset_password(token, NEW_PASSWORD)

    with pytest.raises(InvalidEmailLinkError):
        await harness.password_reset.reset_password(token, "Another-Strong-Pass-1")


async def test_reset_link_expires_after_thirty_minutes(harness: Harness) -> None:
    await harness.register_verified()
    token = await _request_and_get_token(harness)
    harness.clock.advance(timedelta(minutes=30))

    with pytest.raises(InvalidEmailLinkError):
        await harness.password_reset.reset_password(token, NEW_PASSWORD)


async def test_new_request_invalidates_the_earlier_link(harness: Harness) -> None:
    await harness.register_verified()
    first = await _request_and_get_token(harness)
    await _request_and_get_token(harness)

    with pytest.raises(InvalidEmailLinkError):
        await harness.password_reset.reset_password(first, NEW_PASSWORD)


async def test_confirmation_link_cannot_reset_a_password(harness: Harness) -> None:
    await harness.register()
    verify_token = harness.outbox.token_in_last(EmailKind.VERIFY_EMAIL)

    with pytest.raises(InvalidEmailLinkError):
        await harness.password_reset.reset_password(verify_token, NEW_PASSWORD)


async def test_weak_new_password_is_refused_and_link_stays_usable(harness: Harness) -> None:
    await harness.register_verified()
    token = await _request_and_get_token(harness)
    with pytest.raises(FieldValidationError):
        await harness.password_reset.reset_password(token, "short")

    await harness.password_reset.reset_password(token, NEW_PASSWORD)

    assert harness.store.audit_actions()[-1] == AuditAction.PASSWORD_RESET_COMPLETED.value


async def test_reset_lifts_an_active_lockout(harness: Harness) -> None:
    await harness.register_verified()
    for _ in range(5):
        with pytest.raises(InvalidCredentialsError):
            await harness.authentication.login(EMAIL, "Wrong-Password-000")
    token = await _request_and_get_token(harness)

    await harness.password_reset.reset_password(token, NEW_PASSWORD)

    assert harness.user_by_email(EMAIL).is_locked(harness.clock.now()) is False
