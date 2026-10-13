"""IJobQueue on ARQ. The ARQ job id is our job id, which makes enqueuing idempotent.

ARQ refuses a second job with an id it already holds, so re-enqueuing every
unfinished job after a restart cannot run one twice.
"""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from arq import create_pool
from arq.connections import RedisSettings
from arq.jobs import Job
from redis.exceptions import RedisError

from finbot.domain.exceptions import ServiceUnavailableError

DOCUMENT_INGESTION_TASK = "run_document_ingestion"


class _Queue(Protocol):
    async def enqueue_job(self, function: str, *args: object, _job_id: str) -> Job | None: ...

    async def aclose(self) -> None: ...


class ArqJobQueue:
    """Opens its Redis pool on first use; closed by the composition root."""

    def __init__(self, redis_settings: RedisSettings) -> None:
        """Connection settings come from the composition root."""
        self._redis_settings = redis_settings
        self._queue: _Queue | None = None

    async def enqueue_document_ingestion(self, job_id: UUID) -> None:
        """Schedule ingestion; a duplicate of an already-queued job is ignored by ARQ."""
        try:
            if self._queue is None:
                self._queue = await create_pool(self._redis_settings)
            await self._queue.enqueue_job(DOCUMENT_INGESTION_TASK, str(job_id), _job_id=str(job_id))
        except (RedisError, OSError) as error:
            raise ServiceUnavailableError("job queue unavailable") from error

    async def close(self) -> None:
        """Release the Redis connection at shutdown."""
        if self._queue is not None:
            await self._queue.aclose()
            self._queue = None
