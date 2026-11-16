from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from finbot import main
from finbot.config import Settings
from finbot.main import Services, build_health_probes, build_services, create_app
from tests.fakes.harness import Harness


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


async def test_build_services_returns_closers_for_every_pool(test_settings: Settings) -> None:
    services, closers = build_services(test_settings)

    assert services.accounts.refresh_cookie.secure is test_settings.refresh_cookie_secure
    assert services.accounts.rate_limit.attempts == test_settings.auth_rate_limit_attempts
    assert len(closers) == 4
    for close in closers:
        await close()


async def test_account_and_document_services_share_one_rate_limiter(
    test_settings: Settings,
) -> None:
    services, closers = build_services(test_settings)

    assert services.documents.rate_limiter is services.accounts.rate_limiter
    assert services.reconciliation.rate_limiter is services.accounts.rate_limiter
    for close in closers:
        await close()


def test_shutdown_releases_the_resources_the_app_built(
    test_settings: Settings, harness: Harness, monkeypatch: pytest.MonkeyPatch
) -> None:
    closed: list[str] = []

    async def close() -> None:
        closed.append("pool")

    built = Services(
        accounts=harness.account_services(),
        documents=harness.document_services(),
        reconciliation=harness.reconciliation_services(),
        tax=harness.tax_services(),
        admin=harness.admin_services(),
    )
    monkeypatch.setattr(main, "build_services", lambda _: (built, [close]))

    with TestClient(create_app(test_settings, health_probes=[])):
        assert closed == []

    assert closed == ["pool"]


def test_injected_services_are_not_closed_by_the_app(
    test_settings: Settings, harness: Harness, monkeypatch: pytest.MonkeyPatch
) -> None:
    def must_not_build(_: Settings) -> None:
        raise AssertionError("injected services must be used as they are")

    monkeypatch.setattr(main, "build_services", must_not_build)

    with TestClient(
        create_app(
            test_settings,
            health_probes=[],
            account_services=harness.account_services(),
            document_services=harness.document_services(),
            reconciliation_services=harness.reconciliation_services(),
            tax_services=harness.tax_services(),
            admin_services=harness.admin_services(),
        )
    ) as client:
        assert client.get("/api/v1/health/live").status_code == 200
