from __future__ import annotations

import pytest
from redis.asyncio import Redis

from finbot.domain.exceptions import ServiceUnavailableError
from finbot.infrastructure.rate_limiting.redis_rate_limiter import (
    KEY_PREFIX,
    RedisRateLimiter,
    storage_key,
)
from tests.network import closed_local_port


async def test_unreachable_redis_fails_closed() -> None:
    redis = Redis(host="127.0.0.1", port=closed_local_port(), socket_connect_timeout=1)
    try:
        with pytest.raises(ServiceUnavailableError):
            await RedisRateLimiter(redis).allow("login:ip", limit=3, window_seconds=60)
    finally:
        await redis.aclose()


def test_storage_key_is_a_prefixed_digest_of_the_callers_key() -> None:
    key = storage_key("password-reset:areeb@example.com")

    assert key.startswith(KEY_PREFIX)
    assert "areeb" not in key
    assert key == storage_key("password-reset:areeb@example.com")
    assert key != storage_key("password-reset:other@example.com")
