from __future__ import annotations

from fastapi.testclient import TestClient

from finbot.config import Settings
from finbot.main import build_health_probes


def test_build_health_probes_covers_every_store(test_settings: Settings) -> None:
    probes = build_health_probes(test_settings)

    assert sorted(probe.name for probe in probes) == ["neo4j", "postgres", "qdrant", "redis"]


def test_openapi_schema_is_served_under_versioned_prefix(client: TestClient) -> None:
    response = client.get("/api/v1/openapi.json")

    assert response.json()["info"]["title"] == "FinBot API"


def test_cors_allows_configured_frontend_origin(client: TestClient) -> None:
    response = client.options(
        "/api/v1/health/live",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )

    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
