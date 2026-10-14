"""Background job: ingest one uploaded document (UC-04 steps 4-10).

The runner does the work and keeps the ``jobs`` table true; this task only
translates its verdict into queue mechanics - a deferred retry, or done.
"""

from __future__ import annotations

from typing import Any

from finbot.jobs.tasks.runner_task import RunnerLike, run_once

INGESTION_RUNNER_CONTEXT_KEY = "ingestion_runner"
IngestionRunnerLike = RunnerLike


async def run_document_ingestion(ctx: dict[Any, Any], job_id: str) -> str:
    """ARQ entry point; returns the outcome for the job's result record."""
    return await run_once(ctx[INGESTION_RUNNER_CONTEXT_KEY], job_id, "document_ingestion_ran")
