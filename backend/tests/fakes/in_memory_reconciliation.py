"""In-memory transaction and reconciliation repositories for the unit-test unit of work."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from uuid import UUID

from finbot.domain.enums import ImportStatus, RunStatus, Severity
from finbot.domain.models.reconciliation import DiscrepancyFinding, MatchResult, ReconciliationRun
from finbot.domain.models.transaction import ColumnMapping, TransactionImport, TransactionRecord

_SEVERITY_RANK = {Severity.HIGH: 0, Severity.MEDIUM: 1, Severity.LOW: 2}


@dataclass
class ReconciliationState:
    """The M3 part of the in-memory store."""

    imports: dict[UUID, TransactionImport] = field(default_factory=dict)
    records: dict[UUID, TransactionRecord] = field(default_factory=dict)
    runs: dict[UUID, ReconciliationRun] = field(default_factory=dict)
    matches: dict[UUID, list[MatchResult]] = field(default_factory=dict)
    findings: dict[UUID, DiscrepancyFinding] = field(default_factory=dict)

    def copy(self) -> ReconciliationState:
        return ReconciliationState(
            dict(self.imports),
            dict(self.records),
            dict(self.runs),
            {run_id: list(found) for run_id, found in self.matches.items()},
            dict(self.findings),
        )


class InMemoryTransactionRepository:
    def __init__(self, state: ReconciliationState) -> None:
        self._state = state

    async def add_import(self, transaction_import: TransactionImport) -> None:
        self._state.imports[transaction_import.import_id] = transaction_import

    async def get_import(
        self, import_id: UUID, *, for_update: bool = False
    ) -> TransactionImport | None:
        return self._state.imports.get(import_id)

    async def save_import(self, transaction_import: TransactionImport) -> None:
        if transaction_import.import_id not in self._state.imports:
            raise LookupError("cannot save an import that was never added")
        self._state.imports[transaction_import.import_id] = transaction_import

    async def list_imports_for_user(self, user_id: UUID) -> Sequence[TransactionImport]:
        mine = [i for i in self._state.imports.values() if i.user_id == user_id]
        return sorted(mine, key=lambda i: i.uploaded_at, reverse=True)

    async def latest_mapping_for(
        self, user_id: UUID, header_signature: str
    ) -> ColumnMapping | None:
        finished = [
            i
            for i in self._state.imports.values()
            if i.user_id == user_id
            and i.header_signature == header_signature
            and i.status is ImportStatus.IMPORTED
            and i.mapping is not None
        ]
        latest = max(finished, key=lambda i: i.completed_at or i.uploaded_at, default=None)
        return latest.mapping if latest is not None else None

    async def list_unmapped_before(self, uploaded_before: datetime) -> Sequence[TransactionImport]:
        return [
            i
            for i in self._state.imports.values()
            if i.status is ImportStatus.AWAITING_MAPPING and i.uploaded_at < uploaded_before
        ]

    async def list_with_content_for_user(
        self, user_id: UUID, *, for_update: bool = False
    ) -> Sequence[TransactionImport]:
        return [
            i
            for i in self._state.imports.values()
            if i.user_id == user_id and i.wrapped_data_key is not None
        ]

    async def add_records(self, records: Sequence[TransactionRecord]) -> None:
        for record in records:
            self._state.records[record.record_id] = record

    async def delete_records_of_import(self, import_id: UUID) -> int:
        return self._delete(lambda r: r.import_id == import_id)

    async def delete_records_for_user(self, user_id: UUID) -> int:
        return self._delete(lambda r: r.user_id == user_id)

    async def list_records(self, import_ids: Sequence[UUID]) -> Sequence[TransactionRecord]:
        wanted = set(import_ids)
        found = [r for r in self._state.records.values() if r.import_id in wanted]
        return sorted(found, key=lambda r: (str(r.import_id), r.row_number))

    async def count_records(self, import_id: UUID) -> int:
        return sum(1 for r in self._state.records.values() if r.import_id == import_id)

    async def get_record(
        self, record_id: UUID, *, for_update: bool = False
    ) -> TransactionRecord | None:
        return self._state.records.get(record_id)

    async def save_record(self, record: TransactionRecord) -> None:
        if record.record_id not in self._state.records:
            raise LookupError("cannot save a record that was never added")
        self._state.records[record.record_id] = record

    async def delete_record(self, record_id: UUID) -> None:
        self._state.records.pop(record_id, None)

    def _delete(self, matches: Callable[[TransactionRecord], bool]) -> int:
        doomed = [record_id for record_id, r in self._state.records.items() if matches(r)]
        for record_id in doomed:
            del self._state.records[record_id]
        return len(doomed)


class InMemoryReconciliationRepository:
    def __init__(self, state: ReconciliationState) -> None:
        self._state = state

    async def add_run(self, run: ReconciliationRun) -> None:
        self._state.runs[run.run_id] = _sorted_coverage(run)

    async def get_run(self, run_id: UUID, *, for_update: bool = False) -> ReconciliationRun | None:
        return self._state.runs.get(run_id)

    async def save_run(self, run: ReconciliationRun) -> None:
        stored = self._state.runs.get(run.run_id)
        if stored is None:
            raise LookupError("cannot save a run that was never added")
        self._state.runs[run.run_id] = replace(
            run, document_ids=stored.document_ids, import_ids=stored.import_ids
        )

    async def list_runs_for_user(self, user_id: UUID) -> Sequence[ReconciliationRun]:
        mine = [r for r in self._state.runs.values() if r.user_id == user_id]
        return sorted(mine, key=lambda r: r.requested_at, reverse=True)

    async def list_unfinished_runs_for_user(
        self, user_id: UUID, *, for_update: bool = False
    ) -> Sequence[ReconciliationRun]:
        unfinished = {RunStatus.QUEUED, RunStatus.RUNNING}
        return [
            r for r in self._state.runs.values() if r.user_id == user_id and r.status in unfinished
        ]

    async def replace_results(
        self,
        run_id: UUID,
        matches: Sequence[MatchResult],
        findings: Sequence[DiscrepancyFinding],
    ) -> None:
        self._state.matches[run_id] = list(matches)
        for finding_id in [
            f.finding_id for f in self._state.findings.values() if f.run_id == run_id
        ]:
            del self._state.findings[finding_id]
        for finding in findings:
            self._state.findings[finding.finding_id] = finding

    async def list_matches(self, run_id: UUID) -> Sequence[MatchResult]:
        found = self._state.matches.get(run_id, [])
        return sorted(found, key=lambda m: (m.left_ref, m.right_ref, m.method.value))

    async def list_findings(self, run_id: UUID) -> Sequence[DiscrepancyFinding]:
        found = [f for f in self._state.findings.values() if f.run_id == run_id]
        return sorted(
            found, key=lambda f: (_SEVERITY_RANK[f.severity], -f.confidence, f.left_ref or "")
        )

    async def get_finding(
        self, finding_id: UUID, *, for_update: bool = False
    ) -> DiscrepancyFinding | None:
        return self._state.findings.get(finding_id)

    async def save_finding(self, finding: DiscrepancyFinding) -> None:
        if finding.finding_id not in self._state.findings:
            raise LookupError("cannot save a finding that was never added")
        self._state.findings[finding.finding_id] = finding

    async def clear_content_for_user(self, user_id: UUID) -> int:
        runs = {r.run_id for r in self._state.runs.values() if r.user_id == user_id}
        cleared = [f for f in self._state.findings.values() if f.run_id in runs]
        for finding in cleared:
            self._state.findings[finding.finding_id] = finding.content_cleared()
        return len(cleared)


def _sorted_coverage(run: ReconciliationRun) -> ReconciliationRun:
    """Stored coverage comes back sorted, as it does from PostgreSQL."""
    return replace(
        run,
        document_ids=tuple(sorted(run.document_ids)),
        import_ids=tuple(sorted(run.import_ids)),
    )
