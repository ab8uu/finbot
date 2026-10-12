"""The rate limiter against a real Redis: windows, isolation, expiry, privacy."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator

import pytest
from redis.asyncio import Redis

from finbot.infrastructure.rate_limiting.redis_rate_limiter import RedisRateLimiter, storage_key

pytestmark = pytest.mark.integration

LIMIT = 3
WINDOW_SECONDS = 60


@pytest.fixture
async def client(redis_url: str) -> AsyncIterator[Redis]:
    redis = Redis.from_url(redis_url)
    yield redis
    await redis.aclose()


def _unique_key() -> str:
    return f"login:203.0.113.7:{uuid.uuid4()}"


async def test_attempts_up_to_the_limit_are_allowed(client: Redis) -> None:
    limiter = RedisRateLimiter(client)
    key = _unique_key()

    results = [
        await limiter.allow(key, limit=LIMIT, window_seconds=WINDOW_SECONDS)
        for _ in range(LIMIT + 1)
    ]

    assert results == [True, True, True, False]


async def test_keys_are_counted_independently(client: Redis) -> None:
    limiter = RedisRateLimiter(client)
    exhausted = _unique_key()
    for _ in range(LIMIT):
        await limiter.allow(exhausted, limit=LIMIT, window_seconds=WINDOW_SECONDS)

    assert await limiter.allow(_unique_key(), limit=LIMIT, window_seconds=WINDOW_SECONDS)


async def test_a_new_window_starts_after_expiry(client: Redis) -> None:
    limiter = RedisRateLimiter(client)
    key = _unique_key()
    for _ in range(LIMIT + 1):
        await limiter.allow(key, limit=LIMIT, window_seconds=1)

    await asyncio.sleep(1.2)

    assert await limiter.allow(key, limit=LIMIT, window_seconds=1)


async def test_later_attempts_do_not_extend_the_window(client: Redis) -> None:
    limiter = RedisRateLimiter(client)
    key = _unique_key()
    await limiter.allow(key, limit=LIMIT, window_seconds=WINDOW_SECONDS)

    await limiter.allow(key, limit=LIMIT, window_seconds=WINDOW_SECONDS * 10)

    assert 0 < await client.ttl(storage_key(key)) <= WINDOW_SECONDS


async def test_raw_keys_never_reach_redis(client: Redis) -> None:
    limiter = RedisRateLimiter(client)
    key = f"password-reset:areeb@example.com:{uuid.uuid4()}"

    await limiter.allow(key, limit=LIMIT, window_seconds=WINDOW_SECONDS)

    stored = [k.decode() async for k in client.scan_iter("*")]
    assert storage_key(key) in stored
    assert not any("areeb" in k or "203.0.113" in k for k in stored)
