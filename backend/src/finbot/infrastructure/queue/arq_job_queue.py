from __future__ import annotations

from typing import Protocol
from uuid import UUID

from arq import create_pool
from arq.connections import RedisSettings
from arq.jobs import Job
from redis.exceptions import RedisError

from finbot.domain.exceptions import ServiceUnavailableError

DOCUMENT_INGESTION_TASK = "run_document_ingestion"
TRANSACTION_IMPORT_TASK = "run_transaction_import"
RECONCILIATION_TASK = "run_reconciliation"
TAX_QUESTION_TASK = "run_tax_question"
TAX_CALCULATION_TASK = "run_tax_calculation"


class _Queue(Protocol):
    async def enqueue_job(self, function: str, *args: object, _job_id: str) -> Job | None: ...

    async def aclose(self) -> None: ...


class ArqJobQueue:
    def __init__(self, redis_settings: RedisSettings) -> None:
        self._redis_settings = redis_settings
        self._queue: _Queue | None = None

    async def enqueue_document_ingestion(self, job_id: UUID) -> None:
        await self._enqueue(DOCUMENT_INGESTION_TASK, job_id)

    async def enqueue_transaction_import(self, job_id: UUID) -> None:
        await self._enqueue(TRANSACTION_IMPORT_TASK, job_id)

    async def enqueue_reconciliation(self, job_id: UUID) -> None:
        await self._enqueue(RECONCILIATION_TASK, job_id)

    async def enqueue_tax_question(self, job_id: UUID) -> None:
        await self._enqueue(TAX_QUESTION_TASK, job_id)

    async def enqueue_tax_calculation(self, job_id: UUID) -> None:
        await self._enqueue(TAX_CALCULATION_TASK, job_id)

    async def _enqueue(self, task: str, job_id: UUID) -> None:
        try:
            if self._queue is None:
                self._queue = await create_pool(self._redis_settings)
            await self._queue.enqueue_job(task, str(job_id), _job_id=str(job_id))
        except (RedisError, OSError) as error:
            raise ServiceUnavailableError("job queue unavailable") from error

    async def close(self) -> None:
        if self._queue is not None:
            await self._queue.aclose()
            self._queue = None
