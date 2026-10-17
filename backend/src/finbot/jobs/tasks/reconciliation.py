"""Background jobs for M3: store an import's rows (UC-07) and run a reconciliation (UC-08)."""

from __future__ import annotations

from typing import Any

from finbot.jobs.tasks.runner_task import run_once

IMPORT_RUNNER_CONTEXT_KEY = "import_runner"
RECONCILIATION_RUNNER_CONTEXT_KEY = "reconciliation_runner"


async def run_transaction_import(ctx: dict[Any, Any], job_id: str) -> str:
    """ARQ entry point for UC-07 steps 5-8."""
    return await run_once(ctx[IMPORT_RUNNER_CONTEXT_KEY], job_id, "transaction_import_ran")


async def run_reconciliation(ctx: dict[Any, Any], job_id: str) -> str:
    """ARQ entry point for UC-08 steps 4-10."""
    return await run_once(ctx[RECONCILIATION_RUNNER_CONTEXT_KEY], job_id, "reconciliation_ran")
