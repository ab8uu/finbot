from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from finbot.domain.models.reconciliation import DiscrepancyFinding, MatchResult, ReconciliationRun


class IReconciliationRepository(Protocol):
    async def add_run(self, run: ReconciliationRun) -> None: ...

    async def get_run(
        self, run_id: UUID, *, for_update: bool = False
    ) -> ReconciliationRun | None: ...

    async def save_run(self, run: ReconciliationRun) -> None: ...

    async def list_runs_for_user(self, user_id: UUID) -> Sequence[ReconciliationRun]: ...

    async def list_unfinished_runs_for_user(
        self, user_id: UUID, *, for_update: bool = False
    ) -> Sequence[ReconciliationRun]: ...

    async def replace_results(
        self,
        run_id: UUID,
        matches: Sequence[MatchResult],
        findings: Sequence[DiscrepancyFinding],
    ) -> None: ...

    async def list_matches(self, run_id: UUID) -> Sequence[MatchResult]: ...

    async def list_findings(self, run_id: UUID) -> Sequence[DiscrepancyFinding]: ...

    async def get_finding(
        self, finding_id: UUID, *, for_update: bool = False
    ) -> DiscrepancyFinding | None: ...

    async def save_finding(self, finding: DiscrepancyFinding) -> None: ...

    async def clear_content_for_user(self, user_id: UUID) -> int: ...
