"""UC-03 main scenario, email change, A3.3 password change, E1.4 and E3.5."""

from __future__ import annotations

import pytest

from finbot.application.profile_service import ProfileUpdate
from finbot.domain.enums import AuditAction
from finbot.domain.exceptions import (
    FieldValidationError,
    InvalidEmailLinkError,
    InvalidTokenError,
    ServiceUnavailableError,
)
from finbot.interfaces.email_outbox import EmailKind
from tests.unit.application.conftest import NEW_PASSWORD, PASSWORD, Harness

EMAIL = "areeb@example.test"
NEW_EMAIL = "areeb.new@example.test"


async def test_get_profile_returns_current_details(harness: Harness) -> None:
    user = await harness.register_verified()

    profile = await harness.profile.get_profile(user.user_id)

    assert (profile.email, profile.has_consent) == (EMAIL, False)


async def test_rename_is_stored_and_audited(harness: Harness) -> None:
    user = await harness.register_verified()

    updated = await harness.profile.update_profile(
        user.user_id, ProfileUpdate(full_name="Areeb N.")
    )

    assert (updated.full_name, harness.store.state.audit[-1].details["changed_fields"]) == (
        "Areeb N.",
        ["full_name"],
    )


async def test_unchanged_profile_writes_nothing(harness: Harness) -> None:
    user = await harness.register_verified()
    commits = harness.store.commits

    await harness.profile.update_profile(user.user_id, ProfileUpdate(full_name=user.full_name))

    assert harness.store.commits == commits


async def test_email_change_requires_the_current_password(harness: Harness) -> None:
    user = await harness.register_verified()

    with pytest.raises(FieldValidationError) as raised:
        await harness.profile.update_profile(user.user_id, ProfileUpdate(email=NEW_EMAIL))

    assert (raised.value.field, raised.value.reasons) == ("current_password", ["required"])


async def test_email_change_with_wrong_password_is_refused(harness: Harness) -> None:
    user = await harness.register_verified()

    with pytest.raises(FieldValidationError) as raised:
        await harness.profile.update_profile(
            user.user_id, ProfileUpdate(email=NEW_EMAIL, current_password="Wrong-Password-000")
        )

    assert raised.value.reasons == ["incorrect"]


async def test_email_change_leaves_the_new_address_unverified(harness: Harness) -> None:
    user = await harness.register_verified()

    updated = await harness.profile.update_profile(
        user.user_id, ProfileUpdate(email=NEW_EMAIL, current_password=PASSWORD)
    )

    assert (updated.email, updated.is_email_verified) == (NEW_EMAIL, False)


async def test_email_change_sends_link_to_new_and_notice_to_old(harness: Harness) -> None:
    user = await harness.register_verified()

    await harness.profile.update_profile(
        user.user_id, ProfileUpdate(email=NEW_EMAIL, current_password=PASSWORD)
    )

    sent = [(m.kind, m.recipient) for m in harness.outbox.messages[-2:]]
    assert sent == [(EmailKind.VERIFY_EMAIL, NEW_EMAIL), (EmailKind.EMAIL_CHANGED_NOTICE, EMAIL)]


async def test_new_address_is_confirmed_by_its_link(harness: Harness) -> None:
    user = await harness.register_verified()
    await harness.profile.update_profile(
        user.user_id, ProfileUpdate(email=NEW_EMAIL, current_password=PASSWORD)
    )

    await harness.registration.confirm_email(harness.outbox.token_in_last(EmailKind.VERIFY_EMAIL))

    assert harness.user_by_email(NEW_EMAIL).is_email_verified


async def test_old_confirmation_links_stop_working_after_email_change(harness: Harness) -> None:
    user = await harness.register()
    old_link = harness.outbox.token_in_last(EmailKind.VERIFY_EMAIL)
    await harness.profile.update_profile(
        user.user_id, ProfileUpdate(email=NEW_EMAIL, current_password=PASSWORD)
    )

    with pytest.raises(InvalidEmailLinkError):
        await harness.registration.confirm_email(old_link)


async def test_email_already_in_use_is_refused(harness: Harness) -> None:
    await harness.register_verified(NEW_EMAIL)
    user = await harness.register_verified(EMAIL)

    with pytest.raises(FieldValidationError) as raised:
        await harness.profile.update_profile(
            user.user_id, ProfileUpdate(email=NEW_EMAIL, current_password=PASSWORD)
        )

    assert (raised.value.field, raised.value.reasons) == ("email", ["unavailable"])


async def test_failed_validation_stores_no_part_of_the_update(harness: Harness) -> None:
    user = await harness.register_verified()

    with pytest.raises(FieldValidationError):
        await harness.profile.update_profile(
            user.user_id, ProfileUpdate(full_name="Renamed", email=NEW_EMAIL)
        )

    assert harness.user_by_email(EMAIL).full_name == user.full_name


async def test_database_outage_rejects_the_update(harness: Harness) -> None:
    user = await harness.register_verified()
    harness.store.is_unavailable = True

    with pytest.raises(ServiceUnavailableError):
        await harness.profile.update_profile(user.user_id, ProfileUpdate(full_name="Renamed"))


async def test_password_change_requires_the_current_password(harness: Harness) -> None:
    user = await harness.register_verified()

    with pytest.raises(FieldValidationError) as raised:
        await harness.profile.change_password(user.user_id, "Wrong-Password-000", NEW_PASSWORD)

    assert raised.value.field == "current_password"


async def test_password_change_signs_out_every_other_session(harness: Harness) -> None:
    user = await harness.register_verified()
    other_device = await harness.authentication.login(EMAIL, PASSWORD)

    await harness.profile.change_password(user.user_id, PASSWORD, NEW_PASSWORD)

    with pytest.raises(InvalidTokenError):
        await harness.authentication.refresh(other_device.refresh_token)


async def test_password_change_keeps_the_caller_signed_in(harness: Harness) -> None:
    user = await harness.register_verified()

    fresh = await harness.profile.change_password(user.user_id, PASSWORD, NEW_PASSWORD)

    renewed = await harness.authentication.refresh(fresh.refresh_token)
    assert renewed.user.user_id == user.user_id


async def test_password_change_sends_a_confirmation_email(harness: Harness) -> None:
    user = await harness.register_verified()

    await harness.profile.change_password(user.user_id, PASSWORD, NEW_PASSWORD)

    assert harness.outbox.messages[-1].kind is EmailKind.PASSWORD_CHANGED


async def test_password_change_is_audited(harness: Harness) -> None:
    user = await harness.register_verified()

    await harness.profile.change_password(user.user_id, PASSWORD, NEW_PASSWORD)

    assert harness.store.audit_actions()[-1] == AuditAction.PASSWORD_CHANGED.value


async def test_weak_new_password_is_refused(harness: Harness) -> None:
    user = await harness.register_verified()

    with pytest.raises(FieldValidationError) as raised:
        await harness.profile.change_password(user.user_id, PASSWORD, "short")

    assert raised.value.field == "new_password"


async def test_profile_of_deleted_account_is_an_invalid_session(harness: Harness) -> None:
    user = await harness.register_verified()
    del harness.store.state.users[user.user_id]

    with pytest.raises(InvalidTokenError):
        await harness.profile.get_profile(user.user_id)
