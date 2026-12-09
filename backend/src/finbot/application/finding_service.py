from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from finbot.application.reconciliation_views import owned_finding
from finbot.application.record_access import open_records
from finbot.domain.enums import AuditAction, FindingType
from finbot.domain.exceptions import FieldValidationError, InvalidFindingStateError
from finbot.domain.models.audit import AuditEntry, finding_event
from finbot.domain.models.reconciliation import DiscrepancyFinding, ReconciliationRun
from finbot.domain.models.transaction import TransactionRecord
from finbot.interfaces.clock import IClock
from finbot.interfaces.document_cipher import IDocumentCipher
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork, UnitOfWorkFactory
from finbot.services.reconciliation.matching import CandidateRecord
from finbot.services.reconciliation.recheck import recheck

CASE_DEFERRED = "deferred: professional cases (UC-18) are outside the 40% milestone"


@dataclass(frozen=True, slots=True)
class RecordCorrection:
    record_id: UUID
    amount: Decimal | None = None
    remove: bool = False


class FindingService:
    def __init__(
        self, *, unit_of_work: UnitOfWorkFactory, cipher: IDocumentCipher, clock: IClock
    ) -> None:
        self._unit_of_work = unit_of_work
        self._cipher = cipher
        self._clock = clock

    async def accept(self, user_id: UUID, finding_id: UUID, reason: str) -> DiscrepancyFinding:
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            finding, run = await owned_finding(unit, user_id, finding_id, for_update=True)
            accepted = finding.accepted(reason, now)
            await unit.reconciliation.save_finding(accepted)
            await unit.audit.record(_event(AuditAction.FINDING_ACCEPTED, accepted, run, now))
            await unit.commit()
        return accepted

    async def escalate(self, user_id: UUID, finding_id: UUID) -> DiscrepancyFinding:
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            finding, run = await owned_finding(unit, user_id, finding_id, for_update=True)
            records = await open_records(unit, self._cipher, user_id, finding.record_ids)
            payload = case_summary(finding, run, list(records.values()), now.isoformat())
            escalated = finding.escalated(payload, now)
            await unit.reconciliation.save_finding(escalated)
            await unit.audit.record(_event(AuditAction.FINDING_ESCALATED, escalated, run, now))
            await unit.commit()
        return escalated

    async def resolve(
        self, user_id: UUID, finding_id: UUID, correction: RecordCorrection
    ) -> DiscrepancyFinding:
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            finding, run = await owned_finding(unit, user_id, finding_id, for_update=True)
            if not finding.is_open:
                raise InvalidFindingStateError(f"finding is already {finding.resolution_status}")
            record = await _correctable_record(unit, user_id, finding, correction)
            await _apply(unit, record, correction, run=run, finding=finding, now=now)
            remaining = await open_records(unit, self._cipher, user_id, finding.record_ids)
            outcome = recheck(finding, [remaining[r] for r in finding.record_ids if r in remaining])
            if outcome.recheck is None:
                decided, action = finding.resolved(now), AuditAction.FINDING_RESOLVED
            else:
                decided, action = finding.rechecked(outcome.recheck), AuditAction.FINDING_RECHECKED
            await unit.reconciliation.save_finding(decided)
            await unit.audit.record(_event(action, decided, run, now))
            await unit.commit()
        return decided


async def _correctable_record(
    unit: IUnitOfWork, user_id: UUID, finding: DiscrepancyFinding, correction: RecordCorrection
) -> TransactionRecord:
    if not finding.is_resolvable:
        raise InvalidFindingStateError("this finding is accepted or escalated, not corrected")
    if correction.record_id not in finding.record_ids:
        raise FieldValidationError("record_id", ["not_part_of_finding"])
    if finding.finding_type is FindingType.DUPLICATE:
        if not correction.remove or correction.amount is not None:
            raise FieldValidationError("correction", ["remove_a_copy"])
    elif correction.remove or correction.amount is None:
        raise FieldValidationError("correction", ["amount_required"])
    record = await unit.transactions.get_record(correction.record_id, for_update=True)
    if record is None or record.user_id != user_id:
        raise FieldValidationError("record_id", ["record_no_longer_exists"])
    return record


async def _apply(
    unit: IUnitOfWork,
    record: TransactionRecord,
    correction: RecordCorrection,
    *,
    run: ReconciliationRun,
    finding: DiscrepancyFinding,
    now: datetime,
) -> None:
    if correction.amount is not None:
        await unit.transactions.save_record(replace(record, amount=correction.amount))
        action = AuditAction.TRANSACTION_RECORD_CORRECTED
    else:
        await unit.transactions.delete_record(record.record_id)
        action = AuditAction.TRANSACTION_RECORD_REMOVED
    await unit.audit.record(
        finding_event(
            action,
            now,
            actor_id=run.user_id,
            run_id=run.run_id,
            finding_id=finding.finding_id,
            record_id=str(record.record_id),
        )
    )


def case_summary(
    finding: DiscrepancyFinding,
    run: ReconciliationRun,
    records: Sequence[CandidateRecord],
    escalated_at: str,
) -> dict[str, Any]:
    return {
        "finding_id": str(finding.finding_id),
        "run_id": str(run.run_id),
        "finding_type": finding.finding_type.value,
        "severity": finding.severity.value,
        "confidence": finding.confidence,
        "explanation": finding.description,
        "explained": finding.explained,
        "comparison": [
            {
                "field": row.field,
                "document_value": row.document_value,
                "record_value": row.record_value,
                "differs": row.differs,
            }
            for row in finding.comparison
        ],
        "match_method": finding.match_method.value if finding.match_method else None,
        "match_score": finding.match_score,
        "evidence": [
            {
                "record_id": str(record.record_id),
                "date": record.record_date.isoformat(),
                "amount": str(record.amount),
            }
            for record in records
        ],
        "document_ids": [str(document_id) for document_id in run.document_ids],
        "thresholds": {
            "match_threshold": run.thresholds.match_threshold,
            "probable_threshold": run.thresholds.probable_threshold,
            "amount_tolerance": run.thresholds.amount_tolerance,
        },
        "escalated_at": escalated_at,
        "case": CASE_DEFERRED,
    }


def _event(
    action: AuditAction,
    finding: DiscrepancyFinding,
    run: ReconciliationRun,
    now: datetime,
) -> AuditEntry:
    return finding_event(
        action,
        now,
        actor_id=run.user_id,
        run_id=run.run_id,
        finding_id=finding.finding_id,
        finding_type=finding.finding_type.value,
    )
