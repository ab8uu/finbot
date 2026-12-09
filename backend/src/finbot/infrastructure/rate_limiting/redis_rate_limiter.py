from __future__ import annotations

import hashlib

from redis.asyncio import Redis
from redis.exceptions import RedisError

from finbot.domain.exceptions import ServiceUnavailableError

KEY_PREFIX = "finbot:rate:"


def storage_key(key: str) -> str:
    return KEY_PREFIX + hashlib.sha256(key.encode("utf-8")).hexdigest()


class RedisRateLimiter:
    def __init__(self, client: Redis) -> None:
        self._client = client

    async def allow(self, key: str, *, limit: int, window_seconds: int) -> bool:
        redis_key = storage_key(key)
        try:
            async with self._client.pipeline(transaction=True) as pipeline:
                pipeline.incr(redis_key)
                pipeline.expire(redis_key, window_seconds, nx=True)
                attempts, _ = await pipeline.execute()
        except (RedisError, OSError) as error:
            raise ServiceUnavailableError("rate limiter unavailable") from error
        return int(attempts) <= limit
