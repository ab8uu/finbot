"""IReconciliationRepository over PostgreSQL.

A run's coverage (its documents and imports) is written once, with the run,
and never rewritten: a re-run is a new run (UC-08 A2.11). Results are
replaced wholesale, so a retried run cannot leave the matches of an earlier
attempt mixed in with its own.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import case, delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from finbot.domain.enums import RunStatus, Severity
from finbot.domain.models.reconciliation import (
    DiscrepancyFinding,
    FieldComparison,
    MatchResult,
    ReconciliationRun,
    Thresholds,
)
from finbot.infrastructure.database.tables import reconciliation as tables

_Run = tables.ReconciliationRun
_RunDocument = tables.ReconciliationRunDocument
_RunImport = tables.ReconciliationRunImport
_Match = tables.MatchResult
_Finding = tables.DiscrepancyFinding

_SEVERITY_ORDER = case(
    {Severity.HIGH: 0, Severity.MEDIUM: 1, Severity.LOW: 2}, value=_Finding.severity
)


class SqlReconciliationRepository:
    """Runs, matches and findings."""

    def __init__(self, session: AsyncSession) -> None:
        """Operates inside the unit of work's session and transaction."""
        self._session = session

    async def add_run(self, run: ReconciliationRun) -> None:
        """Store the run and exactly what it covers."""
        row = _Run(run_id=run.run_id)
        _copy_run(run, row)
        self._session.add(row)
        await self._session.flush()
        if run.document_ids:
            await self._session.execute(
                insert(_RunDocument),
                [{"run_id": run.run_id, "document_id": d} for d in run.document_ids],
            )
        if run.import_ids:
            await self._session.execute(
                insert(_RunImport), [{"run_id": run.run_id, "import_id": i} for i in run.import_ids]
            )

    async def get_run(self, run_id: UUID, *, for_update: bool = False) -> ReconciliationRun | None:
        """One run with its coverage, optionally locked."""
        row = await self._run_row(run_id, for_update=for_update)
        return await self._to_run(row) if row is not None else None

    async def save_run(self, run: ReconciliationRun) -> None:
        """Persist the run's state; its coverage is left as stored."""
        row = await self._run_row(run.run_id, for_update=False)
        if row is None:
            raise LookupError("run to save does not exist")
        _copy_run(run, row)
        await self._session.flush()

    async def list_runs_for_user(self, user_id: UUID) -> Sequence[ReconciliationRun]:
        """Newest first."""
        statement = select(_Run).where(_Run.user_id == user_id).order_by(_Run.requested_at.desc())
        rows = (await self._session.execute(statement)).scalars().all()
        return [await self._to_run(row) for row in rows]

    async def list_unfinished_runs_for_user(
        self, user_id: UUID, *, for_update: bool = False
    ) -> Sequence[ReconciliationRun]:
        """Queued or running."""
        statement = select(_Run).where(
            _Run.user_id == user_id, _Run.status.in_((RunStatus.QUEUED, RunStatus.RUNNING))
        )
        if for_update:
            statement = statement.with_for_update()
        rows = (await self._session.execute(statement)).scalars().all()
        return [await self._to_run(row) for row in rows]

    async def replace_results(
        self,
        run_id: UUID,
        matches: Sequence[MatchResult],
        findings: Sequence[DiscrepancyFinding],
    ) -> None:
        """Drop any earlier attempt's results and store these."""
        await self._session.execute(delete(_Match).where(_Match.run_id == run_id))
        await self._session.execute(delete(_Finding).where(_Finding.run_id == run_id))
        if matches:
            await self._session.execute(insert(_Match), [_match_values(m) for m in matches])
        if findings:
            await self._session.execute(insert(_Finding), [_finding_values(f) for f in findings])

    async def list_matches(self, run_id: UUID) -> Sequence[MatchResult]:
        """Pairs in a stable order."""
        statement = (
            select(_Match)
            .where(_Match.run_id == run_id)
            .order_by(_Match.left_ref, _Match.right_ref, _Match.match_method)
        )
        return [_to_match(row) for row in (await self._session.execute(statement)).scalars()]

    async def list_findings(self, run_id: UUID) -> Sequence[DiscrepancyFinding]:
        """Most severe first, then most confident."""
        statement = (
            select(_Finding)
            .where(_Finding.run_id == run_id)
            .order_by(_SEVERITY_ORDER, _Finding.confidence.desc(), _Finding.left_ref)
        )
        return [_to_finding(row) for row in (await self._session.execute(statement)).scalars()]

    async def get_finding(
        self, finding_id: UUID, *, for_update: bool = False
    ) -> DiscrepancyFinding | None:
        """One finding, optionally locked."""
        row = await self._finding_row(finding_id, for_update=for_update)
        return _to_finding(row) if row is not None else None

    async def save_finding(self, finding: DiscrepancyFinding) -> None:
        """Persist a decision or re-check."""
        row = await self._finding_row(finding.finding_id, for_update=False)
        if row is None:
            raise LookupError("finding to save does not exist")
        for column, value in _finding_values(finding).items():
            setattr(row, column, value)
        await self._session.flush()

    async def clear_content_for_user(self, user_id: UUID) -> int:
        """One statement over every finding of the user's runs."""
        user_runs = select(_Run.run_id).where(_Run.user_id == user_id)
        result = await self._session.execute(
            update(_Finding)
            .where(_Finding.run_id.in_(user_runs))
            .values(
                description=None, comparison=[], resolution_reason=None, escalation_payload=None
            )
        )
        return int(result.rowcount)  # type: ignore[attr-defined]

    async def _run_row(self, run_id: UUID, *, for_update: bool) -> _Run | None:
        statement = select(_Run).where(_Run.run_id == run_id)
        if for_update:
            statement = statement.with_for_update()
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def _finding_row(self, finding_id: UUID, *, for_update: bool) -> _Finding | None:
        statement = select(_Finding).where(_Finding.finding_id == finding_id)
        if for_update:
            statement = statement.with_for_update()
        return (await self._session.execute(statement)).scalar_one_or_none()

    async def _to_run(self, row: _Run) -> ReconciliationRun:
        documents = await self._session.execute(
            select(_RunDocument.document_id)
            .where(_RunDocument.run_id == row.run_id)
            .order_by(_RunDocument.document_id)
        )
        imports = await self._session.execute(
            select(_RunImport.import_id)
            .where(_RunImport.run_id == row.run_id)
            .order_by(_RunImport.import_id)
        )
        return ReconciliationRun(
            run_id=row.run_id,
            user_id=row.user_id,
            status=row.status,
            thresholds=Thresholds(**row.thresholds),
            document_ids=tuple(documents.scalars()),
            import_ids=tuple(imports.scalars()),
            requested_at=row.requested_at,
            started_at=row.started_at,
            completed_at=row.completed_at,
            record_count=row.record_count,
            entry_count=row.entry_count,
            matched_count=row.matched_count,
            finding_count=row.finding_count,
            aligned_count=row.aligned_count,
            semantic_available=row.semantic_available,
            failure_reason=row.failure_reason,
        )


def _copy_run(run: ReconciliationRun, row: _Run) -> None:
    row.user_id = run.user_id
    row.status = run.status
    row.thresholds = {
        "match_threshold": run.thresholds.match_threshold,
        "probable_threshold": run.thresholds.probable_threshold,
        "amount_tolerance": run.thresholds.amount_tolerance,
    }
    row.requested_at = run.requested_at
    row.started_at = run.started_at
    row.completed_at = run.completed_at
    row.record_count = run.record_count
    row.entry_count = run.entry_count
    row.matched_count = run.matched_count
    row.finding_count = run.finding_count
    row.aligned_count = run.aligned_count
    row.semantic_available = run.semantic_available
    row.failure_reason = run.failure_reason


def _match_values(match: MatchResult) -> dict[str, Any]:
    return {
        "match_id": match.match_id,
        "run_id": match.run_id,
        "left_ref": match.left_ref,
        "right_ref": match.right_ref,
        "match_method": match.method,
        "match_class": match.match_class,
        "score": match.score,
        "reasons": dict(match.reasons) if match.reasons is not None else None,
        "is_selected": match.selected,
    }


def _to_match(row: _Match) -> MatchResult:
    return MatchResult(
        match_id=row.match_id,
        run_id=row.run_id,
        left_ref=row.left_ref,
        right_ref=row.right_ref,
        method=row.match_method,
        match_class=row.match_class,
        score=row.score,
        reasons=row.reasons,
        selected=row.is_selected,
    )


def _finding_values(finding: DiscrepancyFinding) -> dict[str, Any]:
    return {
        "finding_id": finding.finding_id,
        "run_id": finding.run_id,
        "finding_type": finding.finding_type,
        "severity": finding.severity,
        "confidence": finding.confidence,
        "description": finding.description,
        "comparison": [
            {
                "field": row.field,
                "document_value": row.document_value,
                "record_value": row.record_value,
                "differs": row.differs,
            }
            for row in finding.comparison
        ],
        "left_ref": finding.left_ref,
        "record_ids": [str(record_id) for record_id in finding.record_ids],
        "match_method": finding.match_method,
        "match_score": finding.match_score,
        "explained": finding.explained,
        "resolution_status": finding.resolution_status,
        "resolution_reason": finding.resolution_reason,
        "decided_at": finding.decided_at,
        "escalation_payload": (
            dict(finding.escalation_payload) if finding.escalation_payload is not None else None
        ),
    }


def _to_finding(row: _Finding) -> DiscrepancyFinding:
    return DiscrepancyFinding(
        finding_id=row.finding_id,
        run_id=row.run_id,
        finding_type=row.finding_type,
        severity=row.severity,
        confidence=row.confidence,
        description=row.description,
        comparison=tuple(
            FieldComparison(
                field=item["field"],
                document_value=item["document_value"],
                record_value=item["record_value"],
                differs=bool(item["differs"]),
            )
            for item in row.comparison
        ),
        left_ref=row.left_ref,
        record_ids=tuple(UUID(record_id) for record_id in row.record_ids),
        match_method=row.match_method,
        match_score=row.match_score,
        explained=row.explained,
        resolution_status=row.resolution_status,
        resolution_reason=row.resolution_reason,
        decided_at=row.decided_at,
        escalation_payload=row.escalation_payload,
    )
