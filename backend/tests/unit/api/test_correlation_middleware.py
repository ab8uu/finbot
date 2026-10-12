from __future__ import annotations

import json
import uuid

import pytest
from fastapi.testclient import TestClient

from finbot.api.correlation_middleware import CORRELATION_ID_HEADER, resolve_correlation_id

LIVE_PATH = "/api/v1/health/live"


def test_resolve_correlation_id_reuses_well_formed_value() -> None:
    assert resolve_correlation_id("trace-1234-abcd") == "trace-1234-abcd"


@pytest.mark.parametrize(
    "supplied", [None, "", "short", "has space in it", "x" * 65, "a\nb-c-d-e-f"]
)
def test_resolve_correlation_id_replaces_unusable_value_with_uuid(supplied: str | None) -> None:
    resolved = resolve_correlation_id(supplied)

    assert str(uuid.UUID(resolved)) == resolved


def test_response_without_supplied_id_carries_generated_uuid(client: TestClient) -> None:
    response = client.get(LIVE_PATH)

    header = response.headers[CORRELATION_ID_HEADER]
    assert str(uuid.UUID(header)) == header


def test_response_echoes_well_formed_supplied_id(client: TestClient) -> None:
    response = client.get(LIVE_PATH, headers={CORRELATION_ID_HEADER: "client-trace-0001"})

    assert response.headers[CORRELATION_ID_HEADER] == "client-trace-0001"


def test_request_completed_log_carries_correlation_id(
    client: TestClient, capsys: pytest.CaptureFixture[str]
) -> None:
    client.get(LIVE_PATH, headers={CORRELATION_ID_HEADER: "client-trace-0002"})

    events = [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.strip()]
    completed = [event for event in events if event.get("event") == "request_completed"]
    assert completed[-1]["correlation_id"] == "client-trace-0002"


def test_request_completed_log_omits_query_string(
    client: TestClient, capsys: pytest.CaptureFixture[str]
) -> None:
    client.get(f"{LIVE_PATH}?email=someone@example.test")

    output = capsys.readouterr().out
    assert "request_completed" in output
    assert "someone@example.test" not in output
