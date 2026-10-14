"""Contract for the reconciliation aggregate: a run, its matches and its findings."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from finbot.domain.models.reconciliation import DiscrepancyFinding, MatchResult, ReconciliationRun


class IReconciliationRepository(Protocol):
    """Runs and their results, inside the caller's unit of work."""

    async def add_run(self, run: ReconciliationRun) -> None:
        """Store a newly requested run with the documents and imports it covers."""
        ...

    async def get_run(self, run_id: UUID, *, for_update: bool = False) -> ReconciliationRun | None:
        """One run, or None. Lock it when about to change its state."""
        ...

    async def save_run(self, run: ReconciliationRun) -> None:
        """Persist a run's new state; what it covers never changes."""
        ...

    async def list_runs_for_user(self, user_id: UUID) -> Sequence[ReconciliationRun]:
        """The user's runs, newest first."""
        ...

    async def list_unfinished_runs_for_user(
        self, user_id: UUID, *, for_update: bool = False
    ) -> Sequence[ReconciliationRun]:
        """Queued or running runs, which consent withdrawal stops."""
        ...

    async def replace_results(
        self,
        run_id: UUID,
        matches: Sequence[MatchResult],
        findings: Sequence[DiscrepancyFinding],
    ) -> None:
        """Set the run's results to exactly these (a retried run replaces, never merges)."""
        ...

    async def list_matches(self, run_id: UUID) -> Sequence[MatchResult]:
        """Every pair the run compared."""
        ...

    async def list_findings(self, run_id: UUID) -> Sequence[DiscrepancyFinding]:
        """The run's findings, most severe first (UC-09 step 1)."""
        ...

    async def get_finding(
        self, finding_id: UUID, *, for_update: bool = False
    ) -> DiscrepancyFinding | None:
        """One finding, or None."""
        ...

    async def save_finding(self, finding: DiscrepancyFinding) -> None:
        """Persist a decision or a re-check."""
        ...

    async def clear_content_for_user(self, user_id: UUID) -> int:
        """UC-03 A2.3: clear every finding's explanation and evidence; returns how many."""
        ...
