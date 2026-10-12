"""Real-container fixtures for the integration suite (no mocked stores).

Image tags here and in docker-compose.yml must match, so the stack a developer
runs is the stack the tests prove. Without a Docker engine the suite is skipped
locally, but in CI (``CI`` set) a missing engine is a failure, never a skip.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import docker
import pytest
from docker.errors import DockerException
from testcontainers.neo4j import Neo4jContainer
from testcontainers.postgres import PostgresContainer
from testcontainers.qdrant import QdrantContainer
from testcontainers.redis import RedisContainer

POSTGRES_IMAGE = "postgres:16.4-alpine"
REDIS_IMAGE = "redis:7.4-alpine"
QDRANT_IMAGE = "qdrant/qdrant:v1.11.0"
NEO4J_IMAGE = "neo4j:5.23-community"
NEO4J_TEST_PASSWORD = "integration-only"  # noqa: S105 - throwaway container credential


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
