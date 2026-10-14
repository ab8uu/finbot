"""Runner-backed tasks only translate the runner's verdict into queue mechanics."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from arq import Retry

from finbot.jobs.tasks.document_ingestion import (
    INGESTION_RUNNER_CONTEXT_KEY,
    run_document_ingestion,
)
from finbot.jobs.tasks.reconciliation import (
    IMPORT_RUNNER_CONTEXT_KEY,
    RECONCILIATION_RUNNER_CONTEXT_KEY,
    run_reconciliation,
    run_transaction_import,
)
from finbot.orchestration.job_records import RunOutcome, RunResult


class ScriptedRunner:
    def __init__(self, result: RunResult) -> None:
        self.result = result
        self.ran: list[UUID] = []

    async def run(self, job_id: UUID) -> RunResult:
        self.ran.append(job_id)
        return self.result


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


async def test_an_import_job_runs_on_the_import_runner() -> None:
    runner = ScriptedRunner(RunResult(RunOutcome.GAVE_UP))

    outcome = await run_transaction_import({IMPORT_RUNNER_CONTEXT_KEY: runner}, str(uuid4()))

    assert (len(runner.ran), outcome) == (1, "gave_up")


async def test_a_reconciliation_job_runs_on_the_reconciliation_runner() -> None:
    runner = ScriptedRunner(RunResult(RunOutcome.SKIPPED))

    outcome = await run_reconciliation({RECONCILIATION_RUNNER_CONTEXT_KEY: runner}, str(uuid4()))

    assert (len(runner.ran), outcome) == (1, "skipped")
