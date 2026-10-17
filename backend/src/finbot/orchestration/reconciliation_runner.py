"""Runs the reconciliation graph for one job and keeps the ``jobs`` record true.

Each run counts an attempt. An unexpected failure is retried until the third
attempt, after which the run is FAILED with a stable reason the owner sees.
A run whose documents or imports became unusable fails at once - retrying
cannot bring them back - and a run stopped by consent withdrawal simply
ends the job.
"""

from __future__ import annotations

from uuid import UUID

import structlog

from finbot.domain.enums import AuditAction
from finbot.domain.models.audit import run_event
from finbot.domain.models.job import MAX_JOB_ATTEMPTS, Job
from finbot.orchestration.job_records import (
    RunOutcome,
    RunResult,
    finish_job,
    retry_after,
    start_job,
)
from finbot.orchestration.nodes.reconciliation.dependencies import (
    ReconciliationDependencies,
    RunGoneError,
    RunInputsGoneError,
)
from finbot.orchestration.reconciliation_graph import ReconciliationGraph

RUN_GONE = "run no longer runnable"
INPUTS_UNAVAILABLE = "inputs_unavailable"
PROCESSING_FAILED = "processing_failed"

_logger = structlog.get_logger(__name__)


class ReconciliationRunner:
    """One per worker process; safe to call for the same job more than once."""

    def __init__(
        self, dependencies: ReconciliationDependencies, graph: ReconciliationGraph
    ) -> None:
        """The graph is compiled once and reused."""
        self._deps = dependencies
        self._graph = graph

    async def run(self, job_id: UUID) -> RunResult:
        """Run the reconciliation once, if it still needs running."""
        job = await start_job(self._deps.unit_of_work, self._deps.clock, job_id)
        if job is None:
            return RunResult(RunOutcome.SKIPPED)
        try:
            await self._graph.ainvoke({"run_id": job.subject_id})
        except RunGoneError:
            await finish_job(self._deps.unit_of_work, self._deps.clock, job, error=RUN_GONE)
            return RunResult(RunOutcome.SKIPPED)
        except RunInputsGoneError:
            return await self._give_up(job, INPUTS_UNAVAILABLE)
        except Exception as error:  # noqa: BLE001 - a bug must not leave a run stuck
            _logger.error(  # noqa: TRY400 - the traceback could carry record text
                "reconciliation_crashed", job_id=str(job.job_id), error=type(error).__name__
            )
            return await self._failed_attempt(job)
        await finish_job(self._deps.unit_of_work, self._deps.clock, job)
        return RunResult(RunOutcome.FINISHED)

    async def _failed_attempt(self, job: Job) -> RunResult:
        if job.attempt_count >= MAX_JOB_ATTEMPTS:
            return await self._give_up(job, PROCESSING_FAILED)
        now = self._deps.clock.now()
        async with self._deps.unit_of_work() as unit:
            await unit.jobs.save(job.retrying(PROCESSING_FAILED))
            await unit.audit.record(
                run_event(
                    AuditAction.RECONCILIATION_RETRIED,
                    now,
                    actor_id=job.user_id,
                    run_id=job.subject_id,
                    attempt=job.attempt_count,
                )
            )
            await unit.commit()
        return retry_after(job)

    async def _give_up(self, job: Job, reason: str) -> RunResult:
        now = self._deps.clock.now()
        async with self._deps.unit_of_work() as unit:
            await unit.jobs.save(job.failed(now, reason))
            run = await unit.reconciliation.get_run(job.subject_id, for_update=True)
            if run is not None and not run.is_finished:
                await unit.reconciliation.save_run(run.failed(now, reason))
                await unit.audit.record(
                    run_event(
                        AuditAction.RECONCILIATION_FAILED,
                        now,
                        actor_id=run.user_id,
                        run_id=run.run_id,
                        reason=reason,
                    )
                )
            await unit.commit()
        return RunResult(RunOutcome.GAVE_UP)
