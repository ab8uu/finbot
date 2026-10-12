from __future__ import annotations

import pytest

from finbot.infrastructure.health.store_checks import (
    build_neo4j_check,
    build_postgres_check,
    build_qdrant_check,
    build_redis_check,
)
from finbot.infrastructure.health.timed_probe import TimedProbe
from finbot.interfaces.health_probe import ProbeStatus
from tests.integration.conftest import NEO4J_TEST_PASSWORD

pytestmark = pytest.mark.integration

PROBE_TIMEOUT_SECONDS = 15.0
UNUSED_LOCAL_PORT_URL = "postgresql+asyncpg://nobody:nothing@127.0.0.1:1/none"


async def test_postgres_check_real_container_reports_up(postgres_url: str) -> None:
    probe = TimedProbe("postgres", build_postgres_check(postgres_url), PROBE_TIMEOUT_SECONDS)

    result = await probe.check()

    assert result.status is ProbeStatus.UP


async def test_redis_check_real_container_reports_up(redis_url: str) -> None:
    probe = TimedProbe("redis", build_redis_check(redis_url), PROBE_TIMEOUT_SECONDS)

    result = await probe.check()

    assert result.status is ProbeStatus.UP


async def test_qdrant_check_real_container_reports_up(qdrant_url: str) -> None:
    probe = TimedProbe("qdrant", build_qdrant_check(qdrant_url), PROBE_TIMEOUT_SECONDS)

    result = await probe.check()

    assert result.status is ProbeStatus.UP


async def test_neo4j_check_real_container_reports_up(neo4j_uri: str) -> None:
    check = build_neo4j_check(neo4j_uri, "neo4j", NEO4J_TEST_PASSWORD)
    probe = TimedProbe("neo4j", check, PROBE_TIMEOUT_SECONDS)

    result = await probe.check()

    assert result.status is ProbeStatus.UP


async def test_neo4j_check_wrong_password_reports_down(neo4j_uri: str) -> None:
    check = build_neo4j_check(neo4j_uri, "neo4j", "wrong-password")
    probe = TimedProbe("neo4j", check, PROBE_TIMEOUT_SECONDS)

    result = await probe.check()

    assert result.status is ProbeStatus.DOWN


async def test_postgres_check_unreachable_server_reports_down() -> None:
    probe = TimedProbe(
        "postgres", build_postgres_check(UNUSED_LOCAL_PORT_URL), PROBE_TIMEOUT_SECONDS
    )

    result = await probe.check()

    assert result.status is ProbeStatus.DOWN
