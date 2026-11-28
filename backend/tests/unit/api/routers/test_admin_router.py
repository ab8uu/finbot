"""The admin dashboard over HTTP: Platform Admins only, and every control audited."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from finbot.domain.enums import AuditAction, UserRole
from finbot.domain.models.user import User
from tests.fakes.harness import PASSWORD, Harness
from tests.unit.api.routers.conftest import API, bearer, log_in

ADMIN = f"{API}/admin"
ADMIN_EMAIL = "admin@example.test"
USER_EMAIL = "areeb@example.test"


async def _admin(client: TestClient, harness: Harness) -> tuple[dict[str, str], User]:
    admin = await harness.register_verified(ADMIN_EMAIL)
    harness.store.state.users[admin.user_id] = admin.with_role(UserRole.PLATFORM_ADMIN)
    return bearer(log_in(client, ADMIN_EMAIL)), admin


async def test_only_a_platform_admin_reaches_the_dashboard(
    client: TestClient, harness: Harness
) -> None:
    await harness.register_verified(USER_EMAIL)
    headers = bearer(log_in(client, USER_EMAIL))

    for path in ("/overview", "/users", "/audit", "/escalations"):
        refused = client.get(f"{ADMIN}{path}", headers=headers)
        assert (refused.status_code, refused.json()["code"]) == (403, "auth.permission_denied")
    assert client.get(f"{ADMIN}/overview").status_code == 401


async def test_the_overview_counts_the_platform(client: TestClient, harness: Harness) -> None:
    await harness.register_with_consent(USER_EMAIL)
    headers, _ = await _admin(client, harness)

    body = client.get(f"{ADMIN}/overview", headers=headers).json()

    assert body["counts"]["users_by_role"] == {"CITIZEN": 1, "PLATFORM_ADMIN": 1}
    assert (body["counts"]["users_verified"], body["counts"]["users_consented"]) == (2, 1)
    assert body["spend"]["spent_usd"] == 1.25
    assert [rule["tax_year"] for rule in body["rules"]] == [2023, 2024, 2025, 2026, 2027]
    assert all(rule["active"] for rule in body["rules"])


@pytest.mark.parametrize("area", ["accounts", "questions", "documents", "reconciliations"])
async def test_each_overview_tile_opens_a_detailed_page(
    client: TestClient, harness: Harness, area: str
) -> None:
    headers, _ = await _admin(client, harness)

    page = client.get(f"{ADMIN}/insights/{area}", headers=headers)

    assert page.status_code == 200
    assert set(page.json()) >= {"tiles", "breakdowns", "daily", "columns", "rows"}


async def test_detailed_pages_are_admin_only_and_known(
    client: TestClient, harness: Harness
) -> None:
    await harness.register_verified(USER_EMAIL)
    member = bearer(log_in(client, USER_EMAIL))
    headers, _ = await _admin(client, harness)

    assert client.get(f"{ADMIN}/insights/questions", headers=member).status_code == 403
    assert client.get(f"{ADMIN}/insights/payroll", headers=headers).status_code == 422


async def test_users_can_be_searched(client: TestClient, harness: Harness) -> None:
    await harness.register_verified(USER_EMAIL)
    headers, _ = await _admin(client, harness)

    found = client.get(f"{ADMIN}/users", params={"search": "areeb@"}, headers=headers).json()

    assert found["total"] == 1
    assert [row["email"] for row in found["users"]] == [USER_EMAIL]


async def test_users_can_be_filtered_by_role_and_state_and_sorted(
    client: TestClient, harness: Harness
) -> None:
    await harness.register_with_consent(USER_EMAIL)
    await harness.register("new@example.test")
    headers, _ = await _admin(client, harness)

    def emails(**params: str) -> list[str]:
        found = client.get(f"{ADMIN}/users", params=params, headers=headers).json()
        return sorted(row["email"] for row in found["users"])

    assert emails(role="PLATFORM_ADMIN") == [ADMIN_EMAIL]
    assert emails(state="unverified") == ["new@example.test"]
    assert emails(state="no_consent") == sorted([ADMIN_EMAIL, "new@example.test"])
    assert emails(state="suspended") == []
    assert len(emails(sort="name")) == 3
    refused = client.get(f"{ADMIN}/users", params={"state": "deleted"}, headers=headers)
    assert refused.status_code == 422


async def test_a_suspended_account_is_signed_out_and_cannot_sign_in_again(
    client: TestClient, harness: Harness
) -> None:
    user = await harness.register_verified(USER_EMAIL)
    their_headers = bearer(log_in(client, USER_EMAIL))
    headers, admin = await _admin(client, harness)

    suspended = client.post(f"{ADMIN}/users/{user.user_id}/suspend", headers=headers)

    assert suspended.status_code == 200
    assert suspended.json()["suspended_at"] is not None
    assert client.get(f"{API}/profile", headers=their_headers).status_code == 401
    refused = client.post(f"{API}/auth/sessions", json={"email": USER_EMAIL, "password": PASSWORD})
    assert refused.status_code == 401
    audited = [e for e in harness.store.state.audit if e.action is AuditAction.ADMIN_USER_SUSPENDED]
    assert [(e.actor_id, e.details["user_id"]) for e in audited] == [
        (admin.user_id, str(user.user_id))
    ]

    client.post(f"{ADMIN}/users/{user.user_id}/reinstate", headers=headers)
    assert log_in(client, USER_EMAIL)


async def test_an_admin_cannot_suspend_or_demote_themselves(
    client: TestClient, harness: Harness
) -> None:
    headers, admin = await _admin(client, harness)

    suspended = client.post(f"{ADMIN}/users/{admin.user_id}/suspend", headers=headers)
    demoted = client.put(
        f"{ADMIN}/users/{admin.user_id}/role", json={"role": "CITIZEN"}, headers=headers
    )

    assert (suspended.status_code, demoted.status_code) == (422, 422)


async def test_a_role_change_is_audited(client: TestClient, harness: Harness) -> None:
    user = await harness.register_verified(USER_EMAIL)
    headers, _ = await _admin(client, harness)

    changed = client.put(
        f"{ADMIN}/users/{user.user_id}/role", json={"role": "TAX_PROFESSIONAL"}, headers=headers
    )
    log = client.get(f"{ADMIN}/audit", params={"action": "admin."}, headers=headers).json()

    assert changed.json()["role"] == "TAX_PROFESSIONAL"
    assert [(e["action"], e["details"]["to"]) for e in log] == [
        ("admin.role_changed", "TAX_PROFESSIONAL")
    ]


async def test_an_unknown_account_is_not_found(client: TestClient, harness: Harness) -> None:
    headers, _ = await _admin(client, harness)

    missing = client.post(
        f"{ADMIN}/users/00000000-0000-0000-0000-000000000000/unlock", headers=headers
    )

    assert (missing.status_code, missing.json()["code"]) == (404, "user.not_found")
