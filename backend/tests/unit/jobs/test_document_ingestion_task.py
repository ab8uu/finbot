"""The ingestion task only translates the runner's verdict into queue mechanics."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from arq import Retry

from finbot.infrastructure.queue.arq_job_queue import DOCUMENT_INGESTION_TASK
from finbot.jobs.tasks.document_ingestion import (
    INGESTION_RUNNER_CONTEXT_KEY,
    REDIS_CONTEXT_KEY,
    requeue_stalled_jobs,
    run_document_ingestion,
)
from finbot.orchestration.ingestion_runner import RunOutcome, RunResult


class ScriptedRunner:
    def __init__(self, result: RunResult, stalled: list[UUID] | None = None) -> None:
        self.result = result
        self.stalled = stalled or []
        self.ran: list[UUID] = []

    async def run(self, job_id: UUID) -> RunResult:
        self.ran.append(job_id)
        return self.result

    async def stalled_job_ids(self) -> list[UUID]:
        return self.stalled


class RecordingRedis:
    def __init__(self) -> None:
        self.enqueued: list[tuple[str, tuple[object, ...], str]] = []

    async def enqueue_job(self, function: str, *args: object, _job_id: str) -> None:
        self.enqueued.append((function, args, _job_id))


async def test_the_runner_is_given_the_job_id() -> None:
    runner = ScriptedRunner(RunResult(RunOutcome.FINISHED))
    job_id = uuid4()

    outcome = await run_document_ingestion({INGESTION_RUNNER_CONTEXT_KEY: runner}, str(job_id))

    assert (runner.ran, outcome) == ([job_id], "finished")


async def test_a_retry_verdict_defers_the_job() -> None:
    runner = ScriptedRunner(RunResult(RunOutcome.RETRY, retry_in_seconds=60))

    with pytest.raises(Retry) as raised:
        await run_document_ingestion({INGESTION_RUNNER_CONTEXT_KEY: runner}, str(uuid4()))

    assert raised.value.defer_score == 60_000


async def test_stalled_jobs_are_requeued_under_their_own_ids() -> None:
    stalled = [uuid4(), uuid4()]
    redis = RecordingRedis()
    ctx = {
        INGESTION_RUNNER_CONTEXT_KEY: ScriptedRunner(RunResult(RunOutcome.FINISHED), stalled),
        REDIS_CONTEXT_KEY: redis,
    }

    count = await requeue_stalled_jobs(ctx)

    assert count == 2
    assert redis.enqueued == [
        (DOCUMENT_INGESTION_TASK, (str(job_id),), str(job_id)) for job_id in stalled
    ]
