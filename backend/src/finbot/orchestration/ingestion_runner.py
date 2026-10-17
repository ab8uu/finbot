"""Runs the ingestion graph for one job and keeps the ``jobs`` record true.

The graph knows nothing about attempts; this runner does. Each run counts an
attempt. An OCR or masking failure - or any unexpected error - is retried
until the third attempt (UC-04 E3.4, UC-05 E1.2), after which the document
enters Rejected with the reason recorded. A document discarded mid-run
simply ends the job. The runner reports what should happen next and leaves
the queue mechanics (deferral) to the job layer.
"""

from __future__ import annotations

from uuid import UUID

import structlog

from finbot.domain.enums import AuditAction, DocumentStatus, RejectionReason
from finbot.domain.exceptions import InvalidDocumentStateError
from finbot.domain.models.audit import document_event
from finbot.domain.models.document import can_move
from finbot.domain.models.job import MAX_INGESTION_ATTEMPTS, Job
from finbot.interfaces.ocr_engine import OcrEngineError
from finbot.interfaces.pii_masker import PiiMaskingError
from finbot.orchestration.ingestion_graph import IngestionGraph
from finbot.orchestration.job_records import (
    RunOutcome,
    RunResult,
    finish_job,
    retry_after,
    start_job,
)
from finbot.orchestration.nodes.ingestion.dependencies import (
    DocumentGoneError,
    IngestionDependencies,
)

DOCUMENT_GONE = "document no longer processable"
__all__ = ["IngestionRunner", "RunOutcome", "RunResult"]

_logger = structlog.get_logger(__name__)


class IngestionRunner:
    """One per worker process; safe to call for the same job more than once."""

    def __init__(self, dependencies: IngestionDependencies, graph: IngestionGraph) -> None:
        """The graph is compiled once and reused."""
        self._deps = dependencies
        self._graph = graph

    async def run(self, job_id: UUID) -> RunResult:
        """Run the job once, if it still needs running."""
        job = await start_job(self._deps.unit_of_work, self._deps.clock, job_id)
        if job is None:
            return RunResult(RunOutcome.SKIPPED)
        try:
            await self._graph.ainvoke({"document_id": job.subject_id})
        except (DocumentGoneError, InvalidDocumentStateError):
            await finish_job(self._deps.unit_of_work, self._deps.clock, job, error=DOCUMENT_GONE)
            return RunResult(RunOutcome.SKIPPED)
        except OcrEngineError:
            return await self._failed_attempt(job, RejectionReason.OCR_FAILED)
        except PiiMaskingError:
            return await self._failed_attempt(job, RejectionReason.MASKING_FAILED)
        except Exception as error:  # noqa: BLE001 - a bug must not leave a document stuck
            _logger.error("ingestion_crashed", job_id=str(job.job_id), error=type(error).__name__)  # noqa: TRY400
            return await self._failed_attempt(job, RejectionReason.PROCESSING_FAILED)
        await finish_job(self._deps.unit_of_work, self._deps.clock, job)
        return RunResult(RunOutcome.FINISHED)

    async def _failed_attempt(self, job: Job, reason: RejectionReason) -> RunResult:
        now = self._deps.clock.now()
        async with self._deps.unit_of_work() as unit:
            document = await unit.documents.get(job.subject_id, for_update=True)
            if job.attempt_count < MAX_INGESTION_ATTEMPTS:
                await unit.jobs.save(job.retrying(reason.value))
                if document is not None:
                    await unit.audit.record(
                        document_event(
                            AuditAction.DOCUMENT_PROCESSING_RETRIED,
                            now,
                            actor_id=document.user_id,
                            document_id=document.document_id,
                            reason=reason.value,
                            attempt=job.attempt_count,
                        )
                    )
                await unit.commit()
                return retry_after(job)
            await unit.jobs.save(job.failed(now, reason.value))
            if document is not None and can_move(document.status, DocumentStatus.REJECTED):
                await unit.documents.save(document.rejected(reason))
                await unit.audit.record(
                    document_event(
                        AuditAction.DOCUMENT_REJECTED,
                        now,
                        actor_id=document.user_id,
                        document_id=document.document_id,
                        reason=reason.value,
                    )
                )
            await unit.commit()
        return RunResult(RunOutcome.GAVE_UP)
