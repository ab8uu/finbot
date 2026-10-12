"""Real-container fixtures for the integration suite (no mocked stores).

Image tags here and in docker-compose.yml must match, so the stack a developer
runs is the stack the tests prove. Without a Docker engine the suite is skipped
locally, but in CI (``CI`` set) a missing engine is a failure, never a skip.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from dataclasses import dataclass

import docker
import pytest
from docker.errors import DockerException
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy
from testcontainers.neo4j import Neo4jContainer
from testcontainers.postgres import PostgresContainer
from testcontainers.qdrant import QdrantContainer
from testcontainers.redis import RedisContainer

POSTGRES_IMAGE = "postgres:16.4-alpine"
REDIS_IMAGE = "redis:7.4-alpine"
QDRANT_IMAGE = "qdrant/qdrant:v1.11.0"
NEO4J_IMAGE = "neo4j:5.23-community"
MAILHOG_IMAGE = "mailhog/mailhog:v1.0.1"
MAILHOG_SMTP_PORT = 1025
MAILHOG_API_PORT = 8025
NEO4J_TEST_PASSWORD = "integration-only"


def _docker_engine_available() -> bool:
    try:
        docker.from_env().ping()
    except DockerException:
        return False
    return True


@pytest.fixture(scope="session", autouse=True)
def _require_docker() -> None:
    if _docker_engine_available():
        return
    if os.environ.get("CI"):
        pytest.fail("Docker engine unavailable in CI; integration tests must run, not skip")
    pytest.skip("Docker engine unavailable locally; integration suite skipped")


@pytest.fixture(scope="session")
def postgres_url() -> Iterator[str]:
    with PostgresContainer(POSTGRES_IMAGE, driver="asyncpg") as container:
        yield container.get_connection_url()


@pytest.fixture(scope="session")
def redis_url() -> Iterator[str]:
    with RedisContainer(REDIS_IMAGE) as container:
        host = container.get_container_host_ip()
        port = container.get_exposed_port(container.port)
        yield f"redis://{host}:{port}/0"


@pytest.fixture(scope="session")
def qdrant_url() -> Iterator[str]:
    with QdrantContainer(QDRANT_IMAGE) as container:
        yield f"http://{container.rest_host_address}"


@pytest.fixture(scope="session")
def neo4j_uri() -> Iterator[str]:
    with Neo4jContainer(NEO4J_IMAGE, password=NEO4J_TEST_PASSWORD) as container:
        yield container.get_connection_url()


@dataclass(frozen=True, slots=True)
class MailHog:
    """Where to send mail, and where to read back what arrived."""

    smtp_host: str
    smtp_port: int
    api_url: str


@pytest.fixture(scope="session")
def mailhog() -> Iterator[MailHog]:
    container = (
        DockerContainer(MAILHOG_IMAGE)
        .with_exposed_ports(MAILHOG_SMTP_PORT, MAILHOG_API_PORT)
        .waiting_for(HttpWaitStrategy(MAILHOG_API_PORT, "/api/v2/messages"))
    )
    with container:
        host = container.get_container_host_ip()
        yield MailHog(
            smtp_host=host,
            smtp_port=int(container.get_exposed_port(MAILHOG_SMTP_PORT)),
            api_url=f"http://{host}:{container.get_exposed_port(MAILHOG_API_PORT)}",
        )
