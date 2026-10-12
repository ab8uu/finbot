"""Fixed-window IRateLimiter on Redis, shared by every API process.

The window starts with the first attempt: one transaction increments the
counter and sets its expiry only if none is set yet (``EXPIRE ... NX``), so a
crash between the two commands cannot leave a counter that never expires.

Keys are hashed before they reach Redis: callers key by client address and
sometimes by email, and neither belongs in a cache that operators can browse.
If Redis is down the limiter fails closed with ``ServiceUnavailableError``
rather than silently disabling brute-force protection.
"""

from __future__ import annotations

import hashlib

from redis.asyncio import Redis
from redis.exceptions import RedisError

from finbot.domain.exceptions import ServiceUnavailableError

KEY_PREFIX = "finbot:rate:"


def storage_key(key: str) -> str:
    """The Redis key a caller's key is counted under (prefix plus SHA-256)."""
    return KEY_PREFIX + hashlib.sha256(key.encode("utf-8")).hexdigest()


class RedisRateLimiter:
    """Counts attempts per key in the current window."""

    def __init__(self, client: Redis) -> None:
        """The client is owned, and closed, by the composition root."""
        self._client = client

    async def allow(self, key: str, *, limit: int, window_seconds: int) -> bool:
        """Count one attempt; False once ``limit`` attempts fall in the current window."""
        redis_key = storage_key(key)
        try:
            async with self._client.pipeline(transaction=True) as pipeline:
                pipeline.incr(redis_key)
                pipeline.expire(redis_key, window_seconds, nx=True)
                attempts, _ = await pipeline.execute()
        except (RedisError, OSError) as error:
            raise ServiceUnavailableError("rate limiter unavailable") from error
        return int(attempts) <= limit
