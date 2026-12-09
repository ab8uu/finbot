from __future__ import annotations

from dataclasses import asdict
from typing import Protocol

from arq import create_pool
from arq.connections import RedisSettings
from arq.jobs import Job
from redis.exceptions import RedisError

from finbot.domain.exceptions import ServiceUnavailableError
from finbot.interfaces.email_outbox import OutboundEmail

SEND_EMAIL_JOB = "send_transactional_email"


class JobQueue(Protocol):
    async def enqueue_job(self, function: str, *args: object) -> Job | None: ...

    async def aclose(self) -> None: ...


class ArqEmailOutbox:
    def __init__(self, redis_settings: RedisSettings) -> None:
        self._redis_settings = redis_settings
        self._queue: JobQueue | None = None

    async def enqueue(self, message: OutboundEmail) -> None:
        try:
            if self._queue is None:
                self._queue = await create_pool(self._redis_settings)
            await self._queue.enqueue_job(SEND_EMAIL_JOB, asdict(message))
        except (RedisError, OSError) as error:
            raise ServiceUnavailableError("email queue unavailable") from error

    async def close(self) -> None:
        if self._queue is not None:
            await self._queue.aclose()
            self._queue = None
