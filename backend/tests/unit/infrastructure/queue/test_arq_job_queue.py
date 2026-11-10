from __future__ import annotations

from uuid import uuid4

import pytest
from arq.connections import RedisSettings
from redis.exceptions import ConnectionError as RedisConnectionError

from finbot.domain.exceptions import ServiceUnavailableError
from finbot.infrastructure.queue import arq_job_queue
from finbot.infrastructure.queue.arq_job_queue import (
    DOCUMENT_INGESTION_TASK,
    RECONCILIATION_TASK,
    TAX_CALCULATION_TASK,
    TAX_QUESTION_TASK,
    TRANSACTION_IMPORT_TASK,
    ArqJobQueue,
)


class FakePool:
    def __init__(self, *, fails: bool = False) -> None:
        self.jobs: list[tuple[str, tuple[object, ...], str]] = []
        self.closed = False
        self._fails = fails

    async def enqueue_job(self, function: str, *args: object, _job_id: str) -> None:
        if self._fails:
            raise RedisConnectionError("down")
        self.jobs.append((function, args, _job_id))

    async def aclose(self) -> None:
        self.closed = True


@pytest.fixture
def pools(monkeypatch: pytest.MonkeyPatch) -> list[FakePool]:
    opened: list[FakePool] = []

    async def create_pool(_settings: RedisSettings) -> FakePool:
        opened.append(FakePool())
        return opened[-1]

    monkeypatch.setattr(arq_job_queue, "create_pool", create_pool)
    return opened


async def test_the_arq_job_id_is_our_job_id(pools: list[FakePool]) -> None:
    job_id = uuid4()

    await ArqJobQueue(RedisSettings()).enqueue_document_ingestion(job_id)

    assert pools[0].jobs == [(DOCUMENT_INGESTION_TASK, (str(job_id),), str(job_id))]


async def test_imports_and_runs_are_queued_under_their_own_tasks(pools: list[FakePool]) -> None:
    queue = ArqJobQueue(RedisSettings())
    import_job, run_job, question_job, calculation_job = uuid4(), uuid4(), uuid4(), uuid4()

    await queue.enqueue_transaction_import(import_job)
    await queue.enqueue_reconciliation(run_job)
    await queue.enqueue_tax_question(question_job)
    await queue.enqueue_tax_calculation(calculation_job)

    assert [(task, job_id) for task, _, job_id in pools[0].jobs] == [
        (TRANSACTION_IMPORT_TASK, str(import_job)),
        (RECONCILIATION_TASK, str(run_job)),
        (TAX_QUESTION_TASK, str(question_job)),
        (TAX_CALCULATION_TASK, str(calculation_job)),
    ]


async def test_one_pool_serves_every_enqueue_and_is_closed(pools: list[FakePool]) -> None:
    queue = ArqJobQueue(RedisSettings())
    await queue.enqueue_document_ingestion(uuid4())
    await queue.enqueue_document_ingestion(uuid4())

    await queue.close()
    await queue.close()

    assert (len(pools), pools[0].closed) == (1, True)


async def test_an_unreachable_queue_is_a_service_outage(monkeypatch: pytest.MonkeyPatch) -> None:
    async def create_pool(_settings: RedisSettings) -> FakePool:
        return FakePool(fails=True)

    monkeypatch.setattr(arq_job_queue, "create_pool", create_pool)

    with pytest.raises(ServiceUnavailableError):
        await ArqJobQueue(RedisSettings()).enqueue_document_ingestion(uuid4())
