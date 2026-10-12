"""IEmailOutbox that hands messages to the ARQ worker through Redis.

The API never talks to SMTP: queueing takes a millisecond whatever the mail
server is doing, which keeps response times identical across code paths
(UC-01 A1.3) and means a slow or failing mail server cannot fail a request.
Delivery and retries happen in the worker (``finbot.jobs.tasks.email``).
"""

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
    """The slice of ``ArqRedis`` the outbox uses."""

    async def enqueue_job(self, function: str, *args: object) -> Job | None:
        """Queue one job by registered name."""
        ...

    async def aclose(self) -> None:
        """Close the underlying connections."""
        ...


class ArqEmailOutbox:
    """Enqueues one ARQ job per message. The Redis pool is opened on first use."""

    def __init__(self, redis_settings: RedisSettings) -> None:
        """Connection settings come from the composition root."""
        self._redis_settings = redis_settings
        self._queue: JobQueue | None = None

    async def enqueue(self, message: OutboundEmail) -> None:
        """Queue the message as plain data; the worker rebuilds and renders it."""
        try:
            if self._queue is None:
                self._queue = await create_pool(self._redis_settings)
            await self._queue.enqueue_job(SEND_EMAIL_JOB, asdict(message))
        except (RedisError, OSError) as error:
            raise ServiceUnavailableError("email queue unavailable") from error

    async def close(self) -> None:
        """Release the Redis connection at application shutdown."""
        if self._queue is not None:
            await self._queue.aclose()
            self._queue = None
