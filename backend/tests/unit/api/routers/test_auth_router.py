"""UC-01 and UC-02 over HTTP: status codes, bodies, cookies and what is never revealed."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from finbot.api.session_cookie import REFRESH_COOKIE_NAME, REFRESH_COOKIE_PATH
from finbot.interfaces.email_outbox import EmailKind
from tests.fakes.harness import NEW_PASSWORD, PASSWORD, Harness
from tests.unit.api.routers.conftest import API, EMAIL, SESSIONS, bearer, log_in

REGISTRATIONS = f"{API}/auth/registrations"
VERIFICATIONS = f"{API}/auth/email-verifications"
VERIFICATION_EMAILS = f"{API}/auth/verification-emails"
TOKENS = f"{API}/auth/tokens"
CURRENT_SESSION = f"{API}/auth/sessions/current"
RESETS = f"{API}/auth/password-resets"
RESET_CONFIRMATION = f"{API}/auth/password-resets/confirmation"

NEW_ACCOUNT = {
    "full_name": "Sana Mirza",
    "email": "sana@example.com",
    "password": PASSWORD,
    "role": "CITIZEN",
}


def _refresh_cookie_header(client: TestClient) -> str:
    response = client.post(SESSIONS, json={"email": EMAIL, "password": PASSWORD})
    return response.headers["set-cookie"]


# --- UC-01 registration ------------------------------------------------------------


def test_registration_is_accepted_without_a_body(client: TestClient, harness: Harness) -> None:
    response = client.post(REGISTRATIONS, json=NEW_ACCOUNT)

    assert (response.status_code, response.content) == (202, b"")
    assert harness.outbox.messages[-1].kind is EmailKind.VERIFY_EMAIL


async def test_registering_an_existing_email_says_it_is_taken(
    client: TestClient, harness: Harness
) -> None:
    client.post(REGISTRATIONS, json=NEW_ACCOUNT)
    sent = len(harness.outbox.messages)
    second = client.post(REGISTRATIONS, json=NEW_ACCOUNT)

    assert second.status_code == 422
    assert second.json()["errors"][0]["location"] == ["body", "email"]
    assert second.json()["errors"][0]["type"] == "email_taken"
    assert len(harness.outbox.messages) == sent


def test_weak_password_is_refused_with_reasons(client: TestClient) -> None:
    response = client.post(REGISTRATIONS, json={**NEW_ACCOUNT, "password": "short"})

    assert response.status_code == 422
    reasons = {
        e["type"] for e in response.json()["errors"] if e["location"] == ["body", "password"]
    }
    assert "too_short" in reasons


@pytest.mark.parametrize(
    "change",
    [
        {"role": "PLATFORM_ADMIN"},
        {"email": "not-an-email"},
        {"full_name": "   "},
        {"is_admin": True},
    ],
)
def test_malformed_registrations_are_refused(client: TestClient, change: dict[str, object]) -> None:
    response = client.post(REGISTRATIONS, json={**NEW_ACCOUNT, **change})

    assert response.status_code == 422
    assert response.json()["code"] == "request.validation_failed"


@pytest.mark.parametrize(
    ("full_name", "reason"),
    [
        ("Sana123", "name_has_digits"),
        ("12345", "name_has_digits"),
        ("Sana@Mirza", "name_has_symbols"),
        ("Sana 😀", "name_has_symbols"),
        ("<b>Sana</b>", "name_has_symbols"),
        ("Robert'); DROP TABLE users;--", "name_has_symbols"),
        ("Sana" + chr(0x202E) + "azriM", "name_has_symbols"),
        ("Sana\0Mirza", "name_has_symbols"),
        ("!!!", "name_has_symbols"),
        ("S", "name_too_few_letters"),
    ],
)
def test_a_name_with_digits_or_symbols_is_refused(
    client: TestClient, harness: Harness, full_name: str, reason: str
) -> None:
    sent = len(harness.outbox.messages)
    response = client.post(REGISTRATIONS, json={**NEW_ACCOUNT, "full_name": full_name})

    assert response.status_code == 422
    reasons = {
        e["type"] for e in response.json()["errors"] if e["location"] == ["body", "full_name"]
    }
    assert reason in reasons
    assert len(harness.outbox.messages) == sent


@pytest.mark.parametrize("full_name", ["عریب نواز کھوکھر", "Zoë O'Brien-Smith", "Dr. Sana Mirza"])
def test_names_in_any_script_with_real_punctuation_are_accepted(
    client: TestClient, full_name: str
) -> None:
    response = client.post(REGISTRATIONS, json={**NEW_ACCOUNT, "full_name": full_name})

    assert response.status_code == 202


async def test_a_registered_name_is_stored_tidied(client: TestClient, harness: Harness) -> None:
    client.post(REGISTRATIONS, json={**NEW_ACCOUNT, "full_name": "  Sana 	  Mirza "})

    assert harness.user_by_email("sana@example.com").full_name == "Sana Mirza"


class _Robot:
    """A reCAPTCHA check that only passes the token "human"."""

    enabled = True

    async def passed(self, token: str | None, client_ip: str | None) -> bool:
        del client_ip
        return token == "human"


async def test_sign_up_and_sign_in_need_the_robot_check_when_it_is_on(harness: Harness) -> None:
    from dataclasses import replace  # noqa: PLC0415

    from finbot.main import create_app  # noqa: PLC0415
    from tests.conftest import make_test_settings  # noqa: PLC0415

    services = replace(harness.account_services(), human_check=_Robot())
    app = create_app(
        make_test_settings(),
        health_probes=[],
        account_services=services,
        document_services=harness.document_services(),
        reconciliation_services=harness.reconciliation_services(),
        tax_services=harness.tax_services(),
        admin_services=harness.admin_services(),
    )
    with TestClient(app, raise_server_exceptions=False) as guarded:
        unticked = guarded.post(REGISTRATIONS, json=NEW_ACCOUNT)
        ticked = guarded.post(REGISTRATIONS, json={**NEW_ACCOUNT, "captcha_token": "human"})
        await harness.register_verified()
        bot_login = guarded.post(SESSIONS, json={"email": EMAIL, "password": PASSWORD})
        login = guarded.post(
            SESSIONS, json={"email": EMAIL, "password": PASSWORD, "captcha_token": "human"}
        )

    assert unticked.status_code == 422
    assert unticked.json()["errors"][0]["type"] == "captcha_failed"
    assert ticked.status_code == 202
    assert (bot_login.status_code, login.status_code) == (422, 201)


def test_refused_password_is_never_echoed(client: TestClient) -> None:
    response = client.post(REGISTRATIONS, json={**NEW_ACCOUNT, "password": "hunter2-secret"})

    assert "hunter2-secret" not in response.text


async def test_confirmation_link_verifies_the_email_once(
    client: TestClient, harness: Harness
) -> None:
    user = await harness.register()
    token = harness.outbox.token_in_last(EmailKind.VERIFY_EMAIL)

    first = client.post(VERIFICATIONS, json={"token": token})
    second = client.post(VERIFICATIONS, json={"token": token})

    assert first.status_code == 204
    assert harness.store.state.users[user.user_id].is_email_verified
    assert (second.status_code, second.json()["code"]) == (422, "auth.invalid_link")


async def test_signed_in_user_can_ask_for_a_new_confirmation_link(
    client: TestClient, harness: Harness
) -> None:
    await harness.register()
    sent_before = len(harness.outbox.messages)

    response = client.post(VERIFICATION_EMAILS, headers=bearer(log_in(client)))

    assert response.status_code == 202
    assert len(harness.outbox.messages) == sent_before + 1


def test_new_confirmation_link_needs_a_session(client: TestClient) -> None:
    response = client.post(VERIFICATION_EMAILS)

    assert response.status_code == 401
    assert response.headers["www-authenticate"].startswith("Bearer")


# --- UC-02 sign-in -----------------------------------------------------------------


async def test_sign_in_returns_an_access_token_and_the_account(
    client: TestClient, harness: Harness
) -> None:
    await harness.register_verified()

    response = client.post(SESSIONS, json={"email": EMAIL, "password": PASSWORD})

    body = response.json()
    assert response.status_code == 201
    assert body["token_type"] == "bearer"
    assert body["account"]["email"] == EMAIL
    assert "refresh_token" not in body


async def test_refresh_token_travels_only_in_a_strict_httponly_cookie(
    client: TestClient, harness: Harness
) -> None:
    await harness.register_verified()

    cookie = _refresh_cookie_header(client).lower()

    assert cookie.startswith(f"{REFRESH_COOKIE_NAME}=")
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert f"path={REFRESH_COOKIE_PATH}" in cookie


async def test_unverified_account_can_still_sign_in(client: TestClient, harness: Harness) -> None:
    await harness.register()

    response = client.post(SESSIONS, json={"email": EMAIL, "password": PASSWORD})

    assert (response.status_code, response.json()["account"]["email_verified"]) == (201, False)


async def test_wrong_password_and_unknown_email_are_indistinguishable(
    client: TestClient, harness: Harness
) -> None:
    await harness.register_verified()

    wrong = client.post(SESSIONS, json={"email": EMAIL, "password": "Wrong-Password-123"})
    unknown = client.post(SESSIONS, json={"email": "who@example.test", "password": PASSWORD})

    for response in (wrong, unknown):
        body = {k: v for k, v in response.json().items() if k != "correlation_id"}
        assert (response.status_code, body["code"]) == (401, "auth.invalid_credentials")
    assert {k for k in wrong.json() if k != "correlation_id"} == {
        k for k in unknown.json() if k != "correlation_id"
    }


async def test_repeated_attempts_from_one_client_are_throttled(client: TestClient) -> None:
    attempt = {"email": "who@example.test", "password": "Wrong-Password-123"}
    for _ in range(20):
        client.post(SESSIONS, json=attempt)

    response = client.post(SESSIONS, json=attempt)

    assert (response.status_code, response.json()["code"]) == (429, "rate_limit.exceeded")


# --- UC-02 A2.1 refresh and sign-out ------------------------------------------------


async def test_refresh_cookie_buys_a_new_access_token(client: TestClient, harness: Harness) -> None:
    await harness.register_verified()
    log_in(client)

    response = client.post(TOKENS)

    assert response.status_code == 200
    assert response.json()["access_token"]
    assert REFRESH_COOKIE_NAME in response.headers["set-cookie"]


def test_refresh_without_a_cookie_is_refused(client: TestClient) -> None:
    response = client.post(TOKENS)

    assert (response.status_code, response.json()["code"]) == (401, "auth.invalid_token")


async def test_reusing_a_rotated_refresh_cookie_ends_every_session(
    client: TestClient, harness: Harness
) -> None:
    await harness.register_verified()
    log_in(client)
    stolen = client.cookies[REFRESH_COOKIE_NAME]
    client.post(TOKENS)
    rotated = client.cookies[REFRESH_COOKIE_NAME]

    client.cookies.set(REFRESH_COOKIE_NAME, stolen, path=REFRESH_COOKIE_PATH)
    reuse = client.post(TOKENS)
    client.cookies.set(REFRESH_COOKIE_NAME, rotated, path=REFRESH_COOKIE_PATH)
    after = client.post(TOKENS)

    assert (reuse.status_code, after.status_code) == (401, 401)


async def test_sign_out_ends_the_session_and_clears_the_cookie(
    client: TestClient, harness: Harness
) -> None:
    await harness.register_verified()
    log_in(client)
    refresh_token = client.cookies[REFRESH_COOKIE_NAME]

    response = client.delete(CURRENT_SESSION)
    client.cookies.set(REFRESH_COOKIE_NAME, refresh_token, path=REFRESH_COOKIE_PATH)

    assert response.status_code == 204
    assert "max-age=0" in response.headers["set-cookie"].lower()
    assert client.post(TOKENS).status_code == 401


def test_sign_out_without_a_session_still_succeeds(client: TestClient) -> None:
    assert client.delete(CURRENT_SESSION).status_code == 204


# --- UC-02 A1.2 forgotten password -------------------------------------------------


async def test_reset_request_answers_the_same_for_known_and_unknown_emails(
    client: TestClient, harness: Harness
) -> None:
    await harness.register_verified("known@example.com")

    known = client.post(RESETS, json={"email": "known@example.com"})
    unknown = client.post(RESETS, json={"email": "unknown@example.com"})

    assert (
        (known.status_code, known.content)
        == (unknown.status_code, unknown.content)
        == (
            202,
            b"",
        )
    )


async def test_reset_link_sets_a_new_password(client: TestClient, harness: Harness) -> None:
    await harness.register_verified("known@example.com")
    client.post(RESETS, json={"email": "known@example.com"})
    token = harness.outbox.token_in_last(EmailKind.PASSWORD_RESET)

    response = client.post(RESET_CONFIRMATION, json={"token": token, "new_password": NEW_PASSWORD})

    assert response.status_code == 204
    assert log_in(client, "known@example.com", NEW_PASSWORD)


def test_unknown_reset_link_is_refused(client: TestClient) -> None:
    response = client.post(
        RESET_CONFIRMATION, json={"token": "x" * 43, "new_password": NEW_PASSWORD}
    )

    assert (response.status_code, response.json()["code"]) == (422, "auth.invalid_link")


# --- Privacy -----------------------------------------------------------------------


async def test_account_flows_never_log_emails_passwords_or_tokens(
    client: TestClient, harness: Harness, capsys: pytest.CaptureFixture[str]
) -> None:
    client.post(REGISTRATIONS, json=NEW_ACCOUNT)
    token = harness.outbox.token_in_last(EmailKind.VERIFY_EMAIL)
    client.post(VERIFICATIONS, json={"token": token})
    client.post(SESSIONS, json={"email": NEW_ACCOUNT["email"], "password": PASSWORD})
    client.post(SESSIONS, json={"email": NEW_ACCOUNT["email"], "password": "Wrong-Password-1"})
    client.post(RESETS, json={"email": NEW_ACCOUNT["email"]})

    logs = capsys.readouterr().out
    assert "request_completed" in logs
    for secret in ("sana@example.com", "Sana", PASSWORD, "Wrong-Password-1", token):
        assert secret not in logs
