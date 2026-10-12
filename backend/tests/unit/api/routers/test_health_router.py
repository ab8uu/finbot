from __future__ import annotations

from fastapi.testclient import TestClient

from finbot.config import Settings
from finbot.interfaces.health_probe import ProbeStatus
from finbot.main import create_app
from tests.conftest import FakeProbe

LIVE_PATH = "/api/v1/health/live"
READY_PATH = "/api/v1/health/ready"


def _client_with(settings: Settings, probes: list[FakeProbe]) -> TestClient:
    return TestClient(create_app(settings, health_probes=probes), raise_server_exceptions=False)


def test_read_liveness_returns_ok(client: TestClient) -> None:
    response = client.get(LIVE_PATH)

    assert (response.status_code, response.json()) == (200, {"status": "ok"})


def test_read_readiness_all_stores_up_returns_ready(client: TestClient) -> None:
    response = client.get(READY_PATH)

    assert (response.status_code, response.json()["status"]) == (200, "ready")


def test_read_readiness_lists_every_dependency(client: TestClient) -> None:
    response = client.get(READY_PATH)

    names = sorted(item["name"] for item in response.json()["dependencies"])
    assert names == ["neo4j", "postgres", "qdrant", "redis"]


def test_read_readiness_one_store_down_returns_503(test_settings: Settings) -> None:
    probes = [FakeProbe("postgres"), FakeProbe("neo4j", ProbeStatus.DOWN)]

    with _client_with(test_settings, probes) as client:
        response = client.get(READY_PATH)

    assert (response.status_code, response.json()["status"]) == (503, "not_ready")


def test_read_readiness_reports_which_store_is_down(test_settings: Settings) -> None:
    probes = [FakeProbe("postgres"), FakeProbe("neo4j", ProbeStatus.DOWN)]

    with _client_with(test_settings, probes) as client:
        response = client.get(READY_PATH)

    down = [item["name"] for item in response.json()["dependencies"] if item["status"] == "down"]
    assert down == ["neo4j"]
