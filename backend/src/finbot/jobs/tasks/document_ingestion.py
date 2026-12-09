from __future__ import annotations

from typing import Any

from finbot.jobs.tasks.runner_task import RunnerLike, run_once

INGESTION_RUNNER_CONTEXT_KEY = "ingestion_runner"
IngestionRunnerLike = RunnerLike


async def run_document_ingestion(ctx: dict[Any, Any], job_id: str) -> str:
    return await run_once(ctx[INGESTION_RUNNER_CONTEXT_KEY], job_id, "document_ingestion_ran")
