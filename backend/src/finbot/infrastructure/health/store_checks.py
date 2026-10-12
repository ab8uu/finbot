"""One reachability check per backing store, each raising on failure.

These touch real drivers, so they are exercised by the integration suite
against real containers rather than by mocked unit tests.
"""

from __future__ import annotations

import httpx
from neo4j import AsyncGraphDatabase
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from finbot.infrastructure.health.timed_probe import StoreCheck

QDRANT_READINESS_PATH = "/readyz"


def build_postgres_check(database_url: str) -> StoreCheck:
    """Open a connection and run a trivial statement."""

    async def check() -> None:
        engine = create_async_engine(database_url, pool_pre_ping=False)
        try:
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        finally:
            await engine.dispose()

    return check


def build_redis_check(redis_url: str) -> StoreCheck:
    """PING the broker the ARQ worker depends on."""

    async def check() -> None:
        client = Redis.from_url(redis_url)
        try:
            await client.ping()
        finally:
            await client.aclose()

    return check


def build_qdrant_check(qdrant_url: str) -> StoreCheck:
    """Ask Qdrant's readiness endpoint, which is up only once collections can be served."""

    async def check() -> None:
        async with httpx.AsyncClient(base_url=qdrant_url) as client:
            response = await client.get(QDRANT_READINESS_PATH)
            response.raise_for_status()

    return check


def build_neo4j_check(uri: str, user: str, password: str) -> StoreCheck:
    """Verify the driver can reach the Neo4j server and authenticate."""

    async def check() -> None:
        driver = AsyncGraphDatabase.driver(uri, auth=(user, password))
        try:
            await driver.verify_connectivity()
        finally:
            await driver.close()

    return check
