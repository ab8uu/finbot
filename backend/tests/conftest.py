"""Shared test fixtures: deterministic settings and fake collaborators.

Settings are built explicitly with ``_env_file=None`` so a developer's local
``.env`` can never change what a test sees.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from finbot.config import Environment, Settings
from finbot.interfaces.health_probe import ProbeResult, ProbeStatus
from finbot.main import create_app
from tests.fakes.harness import Harness, build_harness
from tests.fakes.reconciliation import ReconciliationHarness

TEST_DATABASE_URL = "postgresql+asyncpg://finbot:test-only@localhost:5432/finbot_test"
TEST_NEO4J_PASSWORD = "test-only-neo4j"
TEST_JWT_SECRET = "test-only-jwt-secret-of-at-least-32-bytes"
# base64url of 32 bytes; test-only.
TEST_DOCUMENT_MASTER_KEY = "dGVzdC1vbmx5LW1hc3Rlci1rZXktb2YtMzItYnl0ZXM="
TEST_IDENTIFIER_HMAC_KEY = "test-only-identifier-key-of-32-bytes!"
FAST_BCRYPT_ROUNDS = 4


class FakeProbe:
    """An IHealthProbe whose answer the test chooses."""

    def __init__(self, name: str, status: ProbeStatus = ProbeStatus.UP) -> None:
        self._name = name
        self._status = status

    @property
    def name(self) -> str:
        return self._name

    async def check(self) -> ProbeResult:
        detail = None if self._status is ProbeStatus.UP else "unreachable"
        return ProbeResult(name=self._name, status=self._status, latency_ms=1.0, detail=detail)


def make_test_settings(**overrides: object) -> Settings:
    """Deterministic settings that never read a developer's .env file."""
    values: dict[str, object] = {
        "environment": Environment.TEST,
        "database_url": SecretStr(TEST_DATABASE_URL),
        "neo4j_password": SecretStr(TEST_NEO4J_PASSWORD),
        "jwt_secret": SecretStr(TEST_JWT_SECRET),
        "document_master_key": SecretStr(TEST_DOCUMENT_MASTER_KEY),
        "identifier_hmac_key": SecretStr(TEST_IDENTIFIER_HMAC_KEY),
        "password_hash_rounds": FAST_BCRYPT_ROUNDS,
        # The test client speaks plain http, which never sends Secure cookies back.
        "refresh_cookie_secure": False,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


@pytest.fixture
def test_settings() -> Settings:
    return make_test_settings()


@pytest.fixture
def healthy_probes() -> list[FakeProbe]:
    return [FakeProbe(name) for name in ("postgres", "redis", "qdrant", "neo4j")]


@pytest.fixture
def harness() -> Harness:
    """Real application services over in-memory stores, starting empty."""
    return build_harness()


@pytest.fixture
def m3(harness: Harness) -> ReconciliationHarness:
    """The M3 services, runners and graph over the same in-memory stores."""
    return ReconciliationHarness(harness)


@pytest.fixture
def app(test_settings: Settings, healthy_probes: list[FakeProbe], harness: Harness) -> FastAPI:
    return create_app(
        test_settings,
        health_probes=healthy_probes,
        account_services=harness.account_services(),
        document_services=harness.document_services(),
        reconciliation_services=harness.reconciliation_services(),
        tax_services=harness.tax_services(),
        admin_services=harness.admin_services(),
    )


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client
