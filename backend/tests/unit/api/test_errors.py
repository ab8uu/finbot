from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from finbot.api.correlation_middleware import CORRELATION_ID_HEADER
from finbot.api.errors import INTERNAL_ERROR_CODE, PROBLEM_CONTENT_TYPE, VALIDATION_FAILED_CODE
from finbot.domain.exceptions import (
    FieldValidationError,
    InvalidTokenError,
    ServiceUnavailableError,
)

SECRET_MESSAGE = "db password is hunter2 for someone@example.test"


@pytest.fixture
def failing_client(app: FastAPI) -> Iterator[TestClient]:
    async def raise_domain_error() -> None:
        raise ServiceUnavailableError(SECRET_MESSAGE)

    async def raise_unexpected_error() -> None:
        raise RuntimeError(SECRET_MESSAGE)

    async def needs_integer(amount: int) -> dict[str, int]:
        return {"amount": amount}

    async def reject_password() -> None:
        raise FieldValidationError("password", ["too_short", "too_common"])

    async def reject_token() -> None:
        raise InvalidTokenError(SECRET_MESSAGE)

    app.add_api_route("/test/domain-error", raise_domain_error)
    app.add_api_route("/test/unexpected-error", raise_unexpected_error)
    app.add_api_route("/test/validated", needs_integer)
    app.add_api_route("/test/rejected-password", reject_password)
    app.add_api_route("/test/rejected-token", reject_token)
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def test_unknown_route_returns_problem_json(failing_client: TestClient) -> None:
    response = failing_client.get("/no/such/route")

    assert response.headers["content-type"] == PROBLEM_CONTENT_TYPE


def test_unknown_route_has_not_found_code(failing_client: TestClient) -> None:
    response = failing_client.get("/no/such/route")

    assert (response.status_code, response.json()["code"]) == (404, "http.not_found")


def test_wrong_method_has_method_not_allowed_code(failing_client: TestClient) -> None:
    response = failing_client.post("/api/v1/health/live")

    assert (response.status_code, response.json()["code"]) == (405, "http.method_not_allowed")


def test_wrong_method_response_lists_allowed_methods(failing_client: TestClient) -> None:
    response = failing_client.post("/api/v1/health/live")

    assert response.headers["allow"] == "GET"


def test_domain_error_maps_to_its_status_and_code(failing_client: TestClient) -> None:
    response = failing_client.get("/test/domain-error")

    assert (response.status_code, response.json()["code"]) == (503, "service.unavailable")


def test_domain_error_message_is_not_returned(failing_client: TestClient) -> None:
    response = failing_client.get("/test/domain-error")

    assert "hunter2" not in response.text


def test_unexpected_error_returns_internal_error_problem(failing_client: TestClient) -> None:
    response = failing_client.get("/test/unexpected-error")

    assert (response.status_code, response.json()["code"]) == (500, INTERNAL_ERROR_CODE)


def test_unexpected_error_message_is_not_returned(failing_client: TestClient) -> None:
    response = failing_client.get("/test/unexpected-error")

    assert "hunter2" not in response.text


def test_unexpected_error_message_is_not_logged(
    failing_client: TestClient, capsys: pytest.CaptureFixture[str]
) -> None:
    failing_client.get("/test/unexpected-error")

    assert "someone@example.test" not in capsys.readouterr().out


def test_unexpected_error_problem_carries_correlation_id(failing_client: TestClient) -> None:
    response = failing_client.get(
        "/test/unexpected-error", headers={CORRELATION_ID_HEADER: "trace-for-500-test"}
    )

    assert response.json()["correlation_id"] == "trace-for-500-test"


def test_validation_error_returns_field_level_errors(failing_client: TestClient) -> None:
    response = failing_client.get("/test/validated", params={"amount": "not-a-number"})

    body = response.json()
    assert (response.status_code, body["code"], body["errors"][0]["location"]) == (
        422,
        VALIDATION_FAILED_CODE,
        ["query", "amount"],
    )


def test_validation_error_never_echoes_submitted_value(failing_client: TestClient) -> None:
    response = failing_client.get("/test/validated", params={"amount": "someone@example.test"})

    assert "someone@example.test" not in response.text


def test_business_rule_rejection_lists_each_reason_for_its_field(
    failing_client: TestClient,
) -> None:
    response = failing_client.get("/test/rejected-password")

    assert response.status_code == 422
    assert response.json()["errors"] == [
        {"location": ["body", "password"], "message": "too_short", "type": "too_short"},
        {"location": ["body", "password"], "message": "too_common", "type": "too_common"},
    ]


def test_rejected_bearer_token_carries_the_rfc_6750_challenge(failing_client: TestClient) -> None:
    response = failing_client.get("/test/rejected-token")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == 'Bearer error="invalid_token"'
    assert SECRET_MESSAGE not in response.text
