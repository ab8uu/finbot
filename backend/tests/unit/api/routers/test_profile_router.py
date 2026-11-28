"""UC-03 over HTTP: the signed-in user's own details, password and consent."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from finbot.api.session_cookie import REFRESH_COOKIE_NAME, REFRESH_COOKIE_PATH
from finbot.domain.enums import UserRole
from finbot.interfaces.email_outbox import EmailKind
from tests.fakes.harness import NEW_PASSWORD, PASSWORD, Harness
from tests.unit.api.routers.conftest import API, bearer, log_in

PROFILE = f"{API}/profile"
PASSWORD_PATH = f"{PROFILE}/password"
WITHDRAWAL_IMPACT = f"{PROFILE}/consent/withdrawal-impact"
CONSENT_GRANTS = f"{PROFILE}/consent-grants"
CONSENT_WITHDRAWALS = f"{PROFILE}/consent-withdrawals"
TOKENS = f"{API}/auth/tokens"


async def _signed_in(client: TestClient, harness: Harness, *, verified: bool = True) -> str:
    if verified:
        await harness.register_verified()
    else:
        await harness.register()
    return log_in(client)


async def test_profile_shows_public_fields_only(client: TestClient, harness: Harness) -> None:
    token = await _signed_in(client, harness)

    response = client.get(PROFILE, headers=bearer(token))

    assert response.status_code == 200
    assert set(response.json()) == {
        "user_id",
        "full_name",
        "email",
        "role",
        "email_verified",
        "consent_granted_at",
        "created_at",
    }


def test_profile_needs_a_valid_access_token(client: TestClient) -> None:
    missing = client.get(PROFILE)
    forged = client.get(PROFILE, headers=bearer("not.a.jwt"))

    assert (missing.status_code, forged.status_code) == (401, 401)


async def test_name_can_be_changed(client: TestClient, harness: Harness) -> None:
    token = await _signed_in(client, harness)

    response = client.patch(PROFILE, headers=bearer(token), json={"full_name": "  Areeb K.  "})

    assert (response.status_code, response.json()["full_name"]) == (200, "Areeb K.")


@pytest.mark.parametrize("full_name", ["Areeb 2", "Areeb#K", "😀😀", "-"])
async def test_a_name_with_digits_or_symbols_cannot_replace_the_old_one(
    client: TestClient, harness: Harness, full_name: str
) -> None:
    token = await _signed_in(client, harness)
    before = client.get(PROFILE, headers=bearer(token)).json()["full_name"]

    response = client.patch(PROFILE, headers=bearer(token), json={"full_name": full_name})

    assert response.status_code == 422
    assert client.get(PROFILE, headers=bearer(token)).json()["full_name"] == before


async def test_email_change_needs_the_current_password(
    client: TestClient, harness: Harness
) -> None:
    token = await _signed_in(client, harness)

    response = client.patch(PROFILE, headers=bearer(token), json={"email": "new@example.com"})

    assert response.status_code == 422
    assert response.json()["errors"] == [
        {"location": ["body", "current_password"], "message": "required", "type": "required"}
    ]


async def test_changed_email_must_be_confirmed_again(client: TestClient, harness: Harness) -> None:
    token = await _signed_in(client, harness)

    response = client.patch(
        PROFILE,
        headers=bearer(token),
        json={"email": "new@example.com", "current_password": PASSWORD},
    )

    body = response.json()
    assert (body["email"], body["email_verified"]) == ("new@example.com", False)
    sent = [m.kind for m in harness.outbox.messages[-2:]]
    assert sent == [EmailKind.VERIFY_EMAIL, EmailKind.EMAIL_CHANGED_NOTICE]


async def test_password_change_keeps_this_session_and_ends_the_others(
    client: TestClient, harness: Harness
) -> None:
    token = await _signed_in(client, harness)
    old_refresh = client.cookies[REFRESH_COOKIE_NAME]

    response = client.put(
        PASSWORD_PATH,
        headers=bearer(token),
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )
    new_refresh = client.cookies[REFRESH_COOKIE_NAME]
    client.cookies.set(REFRESH_COOKIE_NAME, old_refresh, path=REFRESH_COOKIE_PATH)

    assert response.status_code == 200
    assert new_refresh != old_refresh
    assert client.post(TOKENS).status_code == 401


async def test_wrong_current_password_is_refused(client: TestClient, harness: Harness) -> None:
    token = await _signed_in(client, harness)

    response = client.put(
        PASSWORD_PATH,
        headers=bearer(token),
        json={"current_password": "Not-My-Password-1", "new_password": NEW_PASSWORD},
    )

    assert response.status_code == 422
    assert response.json()["errors"][0]["type"] == "incorrect"


async def test_consent_needs_a_confirmed_email(client: TestClient, harness: Harness) -> None:
    token = await _signed_in(client, harness, verified=False)

    response = client.post(CONSENT_GRANTS, headers=bearer(token))

    assert (response.status_code, response.json()["code"]) == (403, "auth.email_not_verified")


async def test_consent_is_granted(client: TestClient, harness: Harness) -> None:
    token = await _signed_in(client, harness)

    response = client.post(CONSENT_GRANTS, headers=bearer(token))

    assert response.status_code == 200
    assert response.json()["consent_granted_at"] is not None


async def test_withdrawal_impact_lists_every_consequence(
    client: TestClient, harness: Harness
) -> None:
    token = await _signed_in(client, harness)

    response = client.get(WITHDRAWAL_IMPACT, headers=bearer(token))

    assert response.status_code == 200
    assert "regrant_does_not_restore" in response.json()["consequences"]


async def test_withdrawal_without_confirmation_changes_nothing(
    client: TestClient, harness: Harness
) -> None:
    token = await _signed_in(client, harness)
    client.post(CONSENT_GRANTS, headers=bearer(token))

    response = client.post(
        CONSENT_WITHDRAWALS, headers=bearer(token), json={"consequences_confirmed": False}
    )

    assert (response.status_code, response.json()["code"]) == (
        422,
        "consent.confirmation_required",
    )
    assert client.get(PROFILE, headers=bearer(token)).json()["consent_granted_at"] is not None


async def test_confirmed_withdrawal_removes_consent(client: TestClient, harness: Harness) -> None:
    token = await _signed_in(client, harness)
    client.post(CONSENT_GRANTS, headers=bearer(token))

    response = client.post(
        CONSENT_WITHDRAWALS, headers=bearer(token), json={"consequences_confirmed": True}
    )

    assert (response.status_code, response.json()["consent_granted_at"]) == (200, None)


def test_unsupported_method_lists_every_method_of_the_path(client: TestClient) -> None:
    response = client.post(PROFILE)

    assert response.status_code == 405
    assert response.headers["allow"] == "GET, PATCH"


SESSIONS_PATH = f"{PROFILE}/sessions"
SIGN_OUT_OTHERS = f"{PROFILE}/sessions/sign-out-others"
EXPORT = f"{PROFILE}/export"
CLOSURE = f"{PROFILE}/closure"


async def test_active_sessions_are_counted(client: TestClient, harness: Harness) -> None:
    token = await _signed_in(client, harness)
    log_in(client)  # a second browser

    response = client.get(SESSIONS_PATH, headers=bearer(token))

    assert response.json() == {"active": 2}


async def test_signing_out_other_devices_keeps_only_this_browser(
    client: TestClient, harness: Harness
) -> None:
    token = await _signed_in(client, harness)
    other_refresh = client.cookies[REFRESH_COOKIE_NAME]
    log_in(client)

    response = client.post(SIGN_OUT_OTHERS, headers=bearer(token))

    assert response.status_code == 200
    fresh = response.json()["access_token"]
    assert client.get(SESSIONS_PATH, headers=bearer(fresh)).json() == {"active": 1}
    # The other browser's refresh token no longer works.
    client.cookies.set(REFRESH_COOKIE_NAME, other_refresh, path=REFRESH_COOKIE_PATH)
    assert client.post(TOKENS).status_code == 401


async def test_export_is_a_json_download_of_the_users_own_data(
    client: TestClient, harness: Harness
) -> None:
    token = await _signed_in(client, harness)

    response = client.get(EXPORT, headers=bearer(token))

    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    body = response.json()
    assert set(body) == {"exported_at", "account", "conversations", "documents", "calculations"}
    assert body["account"]["email"] == "areeb@example.test"
    assert "password_hash" not in response.text


async def test_account_deletion_needs_confirmation(client: TestClient, harness: Harness) -> None:
    token = await _signed_in(client, harness)

    response = client.post(
        CLOSURE, headers=bearer(token), json={"current_password": PASSWORD, "confirmed": False}
    )

    assert response.status_code == 422
    assert client.get(PROFILE, headers=bearer(token)).status_code == 200


async def test_account_deletion_needs_the_right_password(
    client: TestClient, harness: Harness
) -> None:
    token = await _signed_in(client, harness)

    response = client.post(
        CLOSURE,
        headers=bearer(token),
        json={"current_password": "Not-My-Password-1", "confirmed": True},
    )

    assert response.status_code == 422
    assert response.json()["errors"][0]["type"] == "incorrect"


async def test_deleted_account_cannot_sign_in_and_its_owner_is_told(
    client: TestClient, harness: Harness
) -> None:
    token = await _signed_in(client, harness)

    response = client.post(
        CLOSURE, headers=bearer(token), json={"current_password": PASSWORD, "confirmed": True}
    )

    assert response.status_code == 204
    assert client.post(TOKENS).status_code == 401
    signin = client.post(
        f"{API}/auth/sessions", json={"email": "areeb@example.test", "password": PASSWORD}
    )
    assert signin.status_code == 401
    assert harness.outbox.last(EmailKind.ACCOUNT_CLOSED).recipient == "areeb@example.test"
    # The account keeps no personal details, so the address is free again.
    assert all(u.email != "areeb@example.test" for u in harness.store.state.users.values())


async def test_an_administrator_cannot_delete_their_own_account(
    client: TestClient, harness: Harness
) -> None:
    admin = await harness.register_verified()
    harness.store.state.users[admin.user_id] = admin.with_role(UserRole.PLATFORM_ADMIN)
    token = log_in(client)

    response = client.post(
        CLOSURE, headers=bearer(token), json={"current_password": PASSWORD, "confirmed": True}
    )

    assert response.status_code == 403
