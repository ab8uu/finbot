"""Helpers for driving the account endpoints through the real app."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.fakes.harness import PASSWORD

API = "/api/v1"
SESSIONS = f"{API}/auth/sessions"
EMAIL = "areeb@example.test"


def log_in(client: TestClient, email: str = EMAIL, password: str = PASSWORD) -> str:
    """Sign in and return the access token; the refresh cookie stays in the client."""
    response = client.post(SESSIONS, json={"email": email, "password": password})
    assert response.status_code == 201, response.text
    token: str = response.json()["access_token"]
    return token


def bearer(token: str) -> dict[str, str]:
    """The Authorization header for an access token."""
    return {"Authorization": f"Bearer {token}"}
