from __future__ import annotations

from typing import Any

from finbot.jobs.tasks.runner_task import run_once

QUESTION_RUNNER_CONTEXT_KEY = "tax_question_runner"
CALCULATION_RUNNER_CONTEXT_KEY = "tax_calculation_runner"


async def run_tax_question(ctx: dict[Any, Any], job_id: str) -> str:
    return await run_once(ctx[QUESTION_RUNNER_CONTEXT_KEY], job_id, "tax_question_ran")


async def run_tax_calculation(ctx: dict[Any, Any], job_id: str) -> str:
    return await run_once(ctx[CALCULATION_RUNNER_CONTEXT_KEY], job_id, "tax_calculation_ran")
