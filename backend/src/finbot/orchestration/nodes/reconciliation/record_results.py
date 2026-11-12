"""Nodes: UC-08 steps 7-10, join the matchers, classify, and store the report.

``Reconcile`` runs once all three branches have finished (the graph's join),
so the merge sees every matcher's output; the service makes the result
independent of their completion order. ``RecordResults`` stores the matches,
the findings and the completed run in one transaction, which is also what
the owner's poll sees as the notification that the report is ready (step 10).
"""

from __future__ import annotations

import asyncio

from finbot.domain.enums import AuditAction, RunStatus
from finbot.domain.models.audit import run_event
from finbot.orchestration.nodes.reconciliation.dependencies import (
    ReconciliationDependencies,
    RunGoneError,
)
from finbot.orchestration.reconciliation_state import ReconciliationState
from finbot.services.reconciliation.discrepancy_classifier import reconcile


class Reconcile:
    """Merge, pair, classify, explain."""

    async def __call__(self, state: ReconciliationState) -> ReconciliationState:
        """The run's matches and findings."""
        result = await asyncio.to_thread(
            lambda: reconcile(
                state["run_id"],
                documents=state["documents"],
                records=state["records"],
                pairs=state["pairs"],
                matcher_outputs=(state["exact"], state["fuzzy"], state["semantic"]),
                thresholds=state["thresholds"],
            )
        )
        return {"result": result}


class RecordResults:
    """Store the report and complete the run, together."""

    def __init__(self, dependencies: ReconciliationDependencies) -> None:
        """Dependencies are shared by every run."""
        self._deps = dependencies

    async def __call__(self, state: ReconciliationState) -> ReconciliationState:
        """A run stopped meanwhile (consent withdrawn) is left as it is."""
        result, now = state["result"], self._deps.clock.now()
        async with self._deps.unit_of_work() as unit:
            run = await unit.reconciliation.get_run(state["run_id"], for_update=True)
            if run is None or run.status is not RunStatus.RUNNING:
                raise RunGoneError(str(state["run_id"]))
            await unit.reconciliation.replace_results(run.run_id, result.matches, result.findings)
            completed = run.completed(
                now,
                record_count=len(state["records"]) + state.get("aligned_count", 0),
                entry_count=result.entry_count,
                matched_count=result.matched_count,
                finding_count=len(result.findings),
                semantic_available=state["semantic_available"],
                aligned_count=state.get("aligned_count", 0),
            )
            await unit.reconciliation.save_run(completed)
            await unit.audit.record(
                run_event(
                    AuditAction.RECONCILIATION_COMPLETED,
                    now,
                    actor_id=run.user_id,
                    run_id=run.run_id,
                    findings=completed.finding_count,
                    matched=completed.matched_count,
                    entries=completed.entry_count,
                    semantic_available=state["semantic_available"],
                )
            )
            await unit.commit()
        return {}
