"""UC-01 Register Account: main scenario, A1.3, A2.2, E1.3, E2.4, and email confirmation."""

from __future__ import annotations

from datetime import timedelta

import pytest

from finbot.application.registration_service import RegisterCommand
from finbot.domain.enums import AuditAction, EmailTokenPurpose, UserRole
from finbot.domain.exceptions import (
    FieldValidationError,
    InvalidEmailLinkError,
    ServiceUnavailableError,
)
from finbot.interfaces.email_outbox import EmailKind
from tests.unit.application.conftest import FRONTEND, PASSWORD, Harness

EMAIL = "areeb@example.test"


def _command(
    email: str = EMAIL, password: str = PASSWORD, role: UserRole = UserRole.CITIZEN
) -> RegisterCommand:
    return RegisterCommand("Areeb Khokhar", email, password, role)


async def test_register_creates_unverified_account_with_selected_role(harness: Harness) -> None:
    user = await harness.register(role=UserRole.TAX_PROFESSIONAL)

    assert (user.role, user.is_email_verified, user.has_consent) == (
        UserRole.TAX_PROFESSIONAL,
        False,
        False,
    )


async def test_register_stores_a_salted_hash_never_the_password(harness: Harness) -> None:
    user = await harness.register()

    assert PASSWORD not in user.password_hash
    assert harness.hasher.verify(PASSWORD, user.password_hash)


async def test_register_normalises_the_email(harness: Harness) -> None:
    await harness.registration.register(_command(email="  Areeb@Example.TEST "))

    assert harness.user_by_email(EMAIL).email == EMAIL


async def test_register_records_the_registration_in_the_audit_log(harness: Harness) -> None:
    await harness.register()

    assert harness.store.audit_actions() == [AuditAction.ACCOUNT_REGISTERED.value]


async def test_register_queues_a_confirmation_email_with_a_fragment_link(harness: Harness) -> None:
    await harness.register()

    link = harness.outbox.last(EmailKind.VERIFY_EMAIL).link or ""

    assert link.startswith(f"{FRONTEND}/verify-email#token=")


async def test_register_stores_only_the_hash_of_the_confirmation_token(harness: Harness) -> None:
    await harness.register()
    raw = harness.outbox.token_in_last(EmailKind.VERIFY_EMAIL)

    stored = [token.token_hash for token in harness.store.state.email_tokens.values()]

    assert stored == [harness.tokens.hash_opaque_token(raw)]


async def test_existing_email_creates_no_second_account(harness: Harness) -> None:
    await harness.register()

    await harness.registration.register(_command())

    assert len(harness.store.state.users) == 1


async def test_existing_email_emails_the_owner_a_reset_link(harness: Harness) -> None:
    await harness.register()

    await harness.registration.register(_command())

    notice = harness.outbox.last(EmailKind.EXISTING_ACCOUNT_NOTICE)
    assert "/reset-password#token=" in (notice.link or "")


async def test_existing_email_does_the_same_hashing_work_as_a_new_one(harness: Harness) -> None:
    before_new = harness.hasher.hash_calls
    await harness.registration.register(_command(email="new@example.test"))
    new_path_hashes = harness.hasher.hash_calls - before_new

    await harness.registration.register(_command(email="new@example.test"))
    existing_path_hashes = harness.hasher.hash_calls - before_new - new_path_hashes

    assert existing_path_hashes == new_path_hashes == 1


async def test_existing_email_is_audited_against_the_owner(harness: Harness) -> None:
    user = await harness.register()

    await harness.registration.register(_command())

    last = harness.store.state.audit[-1]
    assert (last.action, last.actor_id) == (AuditAction.REGISTRATION_EXISTING_EMAIL, user.user_id)


async def test_weak_password_is_refused_with_field_reasons(harness: Harness) -> None:
    with pytest.raises(FieldValidationError) as raised:
        await harness.registration.register(_command(password="short"))

    assert (raised.value.field, "too_short" in raised.value.reasons) == ("password", True)


async def test_weak_password_stores_nothing(harness: Harness) -> None:
    with pytest.raises(FieldValidationError):
        await harness.registration.register(_command(password="short"))

    assert (harness.store.state.users, harness.store.state.audit) == ({}, [])


async def test_platform_admin_role_cannot_be_self_registered(harness: Harness) -> None:
    with pytest.raises(FieldValidationError) as raised:
        await harness.registration.register(_command(role=UserRole.PLATFORM_ADMIN))

    assert raised.value.field == "role"


async def test_database_outage_stores_no_partial_account(harness: Harness) -> None:
    harness.store.is_unavailable = True

    with pytest.raises(ServiceUnavailableError):
        await harness.registration.register(_command())

    assert harness.store.state.users == {}


async def test_database_outage_sends_no_email(harness: Harness) -> None:
    harness.store.is_unavailable = True

    with pytest.raises(ServiceUnavailableError):
        await harness.registration.register(_command())

    assert harness.outbox.messages == []


async def test_confirm_email_marks_the_address_verified(harness: Harness) -> None:
    user = await harness.register_verified()

    assert user.is_email_verified


async def test_confirmation_link_works_only_once(harness: Harness) -> None:
    await harness.register()
    raw = harness.outbox.token_in_last(EmailKind.VERIFY_EMAIL)
    await harness.registration.confirm_email(raw)

    with pytest.raises(InvalidEmailLinkError):
        await harness.registration.confirm_email(raw)


async def test_expired_confirmation_link_is_refused(harness: Harness) -> None:
    await harness.register()
    raw = harness.outbox.token_in_last(EmailKind.VERIFY_EMAIL)
    harness.clock.advance(timedelta(hours=24))

    with pytest.raises(InvalidEmailLinkError):
        await harness.registration.confirm_email(raw)


async def test_unknown_confirmation_link_is_refused(harness: Harness) -> None:
    with pytest.raises(InvalidEmailLinkError):
        await harness.registration.confirm_email("not-a-real-token")


async def test_reset_link_cannot_be_used_as_a_confirmation_link(harness: Harness) -> None:
    await harness.register()
    await harness.registration.register(_command())
    reset_raw = harness.outbox.token_in_last(EmailKind.EXISTING_ACCOUNT_NOTICE)

    with pytest.raises(InvalidEmailLinkError):
        await harness.registration.confirm_email(reset_raw)


async def test_resend_verification_invalidates_the_previous_link(harness: Harness) -> None:
    user = await harness.register()
    first = harness.outbox.token_in_last(EmailKind.VERIFY_EMAIL)

    await harness.registration.resend_verification(user.user_id)

    with pytest.raises(InvalidEmailLinkError):
        await harness.registration.confirm_email(first)


async def test_resend_verification_link_confirms_the_address(harness: Harness) -> None:
    user = await harness.register()
    await harness.registration.resend_verification(user.user_id)

    await harness.registration.confirm_email(harness.outbox.token_in_last(EmailKind.VERIFY_EMAIL))

    assert harness.user_by_email(EMAIL).is_email_verified


async def test_resend_for_verified_account_sends_nothing(harness: Harness) -> None:
    user = await harness.register_verified()
    sent = len(harness.outbox.messages)

    await harness.registration.resend_verification(user.user_id)

    assert len(harness.outbox.messages) == sent


async def test_only_one_unused_verification_token_exists_after_resend(harness: Harness) -> None:
    user = await harness.register()
    await harness.registration.resend_verification(user.user_id)

    unused = [
        t
        for t in harness.store.state.email_tokens.values()
        if t.purpose is EmailTokenPurpose.VERIFY and t.consumed_at is None
    ]

    assert len(unused) == 1
