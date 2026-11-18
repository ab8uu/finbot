"""A QA sweep of every endpoint: hostile and malformed input never breaks the server.

For each operation in the OpenAPI schema, a signed-in citizen sends the inputs a
careless or malicious client would: wrong types, empty and huge values, emoji,
null bytes, markup, SQL, path traversal, ids that are not ids and ids that
belong to nobody. Whatever the input, the answer must be a 4xx with a problem
body (or a success), never a 5xx; and nothing but the public auth routes may
answer a request without a session.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from tests.fakes.harness import Harness
from tests.unit.api.routers.conftest import bearer, log_in

SCHEMA = json.loads((Path(__file__).resolve().parents[3] / "openapi.json").read_text("utf-8"))
OPERATIONS = [
    (method.upper(), path, spec)
    for path, item in SCHEMA["paths"].items()
    for method, spec in item.items()
    if method in {"get", "post", "put", "patch", "delete"}
]
# Routes anyone may call: signing up, in, out, verifying, resetting, health.
PUBLIC = (
    "/api/v1/auth/registrations",
    "/api/v1/auth/sessions",
    "/api/v1/auth/tokens",
    "/api/v1/auth/email-verifications",
    "/api/v1/auth/password-resets",
    "/api/v1/auth/sessions/current",
    "/api/v1/health",
    "/ready",
    "/metrics",
)

NASTY_STRINGS = [
    "",
    " ",
    "a" * 100_000,
    "😀" * 500,
    "\x00",
    "<script>alert(1)</script>",
    "'; DROP TABLE users;--",
    "../../../../etc/passwd",
    "%00%2e%2e%2f",
    chr(0x202E) + chr(0x200B),
    "null",
    "-1",
    "1e309",
    "NaN",
]
NASTY_VALUES: list[Any] = [
    *NASTY_STRINGS,
    None,
    0,
    -1,
    10**30,
    -(10**30),
    1.5,
    True,
    [],
    {},
    [None] * 50,
    {"$ne": None},
]
PATH_IDS = ["not-a-uuid", str(uuid4()), "00000000-0000-0000-0000-000000000000", "1", "%2e%2e"]
BODIES: list[Any] = [None, [], "text", 12, {"unexpected": 1}, {"a": {"b": {"c": [[[[1]]]]}}}]


def _fill(path: str, value: str) -> str:
    parts = path.split("/")
    return "/".join(value if p.startswith("{") and p.endswith("}") else p for p in parts)


def _body_fields(spec: dict[str, Any]) -> list[str]:
    content = spec.get("requestBody", {}).get("content", {})
    schema = content.get("application/json", {}).get("schema", {})
    ref = schema.get("$ref", "")
    if ref:
        schema = SCHEMA["components"]["schemas"][ref.rsplit("/", 1)[1]]
    return list(schema.get("properties", {}))


def _query_names(spec: dict[str, Any]) -> list[str]:
    return [p["name"] for p in spec.get("parameters", []) if p.get("in") == "query"]


def _cases() -> Iterator[Any]:
    for method, path, spec in OPERATIONS:
        yield pytest.param(method, path, spec, id=f"{method} {path}")


def _assert_handled(response: Response, what: str) -> None:
    assert response.status_code < 500, f"{what} -> {response.status_code}: {response.text[:300]}"


@pytest.mark.parametrize(("method", "path", "spec"), list(_cases()))
async def test_no_input_makes_the_server_fail(
    client: TestClient, harness: Harness, method: str, path: str, spec: dict[str, Any]
) -> None:
    await harness.register_with_consent()
    headers = bearer(log_in(client))
    fields = _body_fields(spec)
    queries = _query_names(spec)
    for path_id in PATH_IDS:
        url = _fill(path, path_id)
        response = client.request(method, url, headers=headers)
        _assert_handled(response, f"{method} {url}")
        for body in BODIES:
            response = client.request(method, url, headers=headers, json=body)
            _assert_handled(response, f"{method} {url} body={body!r:.60}")
        for field in fields:
            for value in NASTY_VALUES:
                response = client.request(method, url, headers=headers, json={field: value})
                _assert_handled(response, f"{method} {url} {field}={value!r:.60}")
        for name in queries:
            for value in [*NASTY_STRINGS[:2], "a" * 4000, *NASTY_STRINGS[3:]]:
                response = client.request(method, url, headers=headers, params={name: value})
                _assert_handled(response, f"{method} {url}?{name}={value!r:.60}")
        response = client.request(
            method, url, headers={**headers, "Content-Type": "application/json"}, content=b"{bad"
        )
        _assert_handled(response, f"{method} {url} broken JSON")


@pytest.mark.parametrize(("method", "path", "spec"), list(_cases()))
def test_nothing_private_answers_without_a_session(
    client: TestClient, method: str, path: str, spec: dict[str, Any]
) -> None:
    del spec
    if path.startswith(PUBLIC) or not path.startswith("/api/"):
        pytest.skip("public route")
    url = _fill(path, str(uuid4()))
    for headers in ({}, {"Authorization": "Bearer junk"}, {"Authorization": "Basic YTpi"}):
        response = client.request(method, url, headers=headers, json={})
        assert response.status_code == 401, f"{method} {url} {headers} -> {response.status_code}"
