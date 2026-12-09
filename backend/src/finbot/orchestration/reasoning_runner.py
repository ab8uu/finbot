from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from uuid import UUID

import structlog

from finbot.domain.enums import AuditAction
from finbot.domain.models.audit import calculation_event, query_event
from finbot.domain.models.job import MAX_JOB_ATTEMPTS, Job
from finbot.interfaces.pii_masker import PiiMaskingError
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork
from finbot.orchestration.job_records import (
    RunOutcome,
    RunResult,
    finish_job,
    retry_after,
    start_job,
)
from finbot.orchestration.nodes.reasoning.dependencies import (
    ReasoningDependencies,
    SubjectGoneError,
)
from finbot.orchestration.reasoning_graph import CalculationGraph, QuestionGraph
from finbot.services.retrieval.retriever import RetrievalUnavailableError

SUBJECT_GONE = "subject no longer runnable"
MASKING_FAILED = "masking_failed"
RETRIEVAL_UNAVAILABLE = "retrieval_unavailable"
PROCESSING_FAILED = "processing_failed"

_logger = structlog.get_logger(__name__)


def _reason(error: Exception) -> str:
    if isinstance(error, PiiMaskingError):
        return MASKING_FAILED
    if isinstance(error, RetrievalUnavailableError):
        return RETRIEVAL_UNAVAILABLE
    return PROCESSING_FAILED


class _GraphRunner(ABC):
    def __init__(self, dependencies: ReasoningDependencies, event: str) -> None:
        self._deps = dependencies
        self._event = event

    async def _run(self, job_id: UUID, invoke: Callable[[UUID], Awaitable[object]]) -> RunResult:
        job = await start_job(self._deps.unit_of_work, self._deps.clock, job_id)
        if job is None:
            return RunResult(RunOutcome.SKIPPED)
        try:
            await invoke(job.subject_id)
        except SubjectGoneError:
            await finish_job(self._deps.unit_of_work, self._deps.clock, job, error=SUBJECT_GONE)
            return RunResult(RunOutcome.SKIPPED)
        except Exception as error:  # noqa: BLE001 - a bug must not leave a request stuck
            _logger.error(  # noqa: TRY400 - the traceback could carry the question
                self._event, job_id=str(job.job_id), error=type(error).__name__
            )
            reason = _reason(error)
            if job.attempt_count >= MAX_JOB_ATTEMPTS:
                return await self._give_up(job, reason)
            async with self._deps.unit_of_work() as unit:
                await unit.jobs.save(job.retrying(reason))
                await unit.commit()
            return retry_after(job)
        await finish_job(self._deps.unit_of_work, self._deps.clock, job)
        return RunResult(RunOutcome.FINISHED)

    async def _give_up(self, job: Job, reason: str) -> RunResult:
        async with self._deps.unit_of_work() as unit:
            await unit.jobs.save(job.failed(self._deps.clock.now(), reason))
            await self._fail_subject(unit, job, reason)
            await unit.commit()
        return RunResult(RunOutcome.GAVE_UP)

    @abstractmethod
    async def _fail_subject(self, unit: IUnitOfWork, job: Job, reason: str) -> None: ...


class QuestionRunner(_GraphRunner):
    def __init__(self, dependencies: ReasoningDependencies, graph: QuestionGraph) -> None:
        super().__init__(dependencies, "tax_question_crashed")
        self._graph = graph

    async def run(self, job_id: UUID) -> RunResult:
        return await self._run(job_id, lambda subject: self._graph.ainvoke({"query_id": subject}))

    async def _fail_subject(self, unit: IUnitOfWork, job: Job, reason: str) -> None:
        query = await unit.tax.get_query(job.subject_id, for_update=True)
        if query is None or query.is_finished:
            return
        now = self._deps.clock.now()
        await unit.tax.save_query(query.failed(now, reason))
        await unit.audit.record(
            query_event(
                AuditAction.TAX_QUESTION_FAILED,
                now,
                actor_id=query.user_id,
                query_id=query.query_id,
                reason=reason,
            )
        )


class CalculationRunner(_GraphRunner):
    def __init__(self, dependencies: ReasoningDependencies, graph: CalculationGraph) -> None:
        super().__init__(dependencies, "tax_calculation_crashed")
        self._graph = graph

    async def run(self, job_id: UUID) -> RunResult:
        return await self._run(
            job_id, lambda subject: self._graph.ainvoke({"calculation_id": subject})
        )

    async def _fail_subject(self, unit: IUnitOfWork, job: Job, reason: str) -> None:
        calculation = await unit.tax.get_calculation(job.subject_id, for_update=True)
        if calculation is None or calculation.is_finished:
            return
        now = self._deps.clock.now()
        await unit.tax.save_calculation(calculation.failed(now, reason))
        await unit.audit.record(
            calculation_event(
                AuditAction.TAX_CALCULATION_FAILED,
                now,
                actor_id=calculation.user_id,
                calculation_id=calculation.calculation_id,
                reason=reason,
            )
        )
