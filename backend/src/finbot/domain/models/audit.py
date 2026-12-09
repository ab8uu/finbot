from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from finbot.domain.enums import AuditAction

AuditDetailValue = str | int | bool | None | list[str]


@dataclass(frozen=True, slots=True)
class AuditEntry:
    action: AuditAction
    occurred_at: datetime
    actor_id: UUID | None = None
    details: dict[str, AuditDetailValue] = field(default_factory=dict)


def document_event(
    action: AuditAction,
    occurred_at: datetime,
    *,
    actor_id: UUID,
    document_id: UUID,
    **extra: AuditDetailValue,
) -> AuditEntry:
    return AuditEntry(action, occurred_at, actor_id, {"document_id": str(document_id), **extra})


def import_event(
    action: AuditAction,
    occurred_at: datetime,
    *,
    actor_id: UUID,
    import_id: UUID,
    **extra: AuditDetailValue,
) -> AuditEntry:
    return AuditEntry(action, occurred_at, actor_id, {"import_id": str(import_id), **extra})


def run_event(
    action: AuditAction,
    occurred_at: datetime,
    *,
    actor_id: UUID,
    run_id: UUID,
    **extra: AuditDetailValue,
) -> AuditEntry:
    return AuditEntry(action, occurred_at, actor_id, {"run_id": str(run_id), **extra})


def finding_event(
    action: AuditAction,
    occurred_at: datetime,
    *,
    actor_id: UUID,
    run_id: UUID,
    finding_id: UUID,
    **extra: AuditDetailValue,
) -> AuditEntry:
    return AuditEntry(
        action,
        occurred_at,
        actor_id,
        {"run_id": str(run_id), "finding_id": str(finding_id), **extra},
    )


def retrieval_event(
    action: AuditAction,
    occurred_at: datetime,
    *,
    actor_id: UUID,
    retrieval_id: UUID,
    **extra: AuditDetailValue,
) -> AuditEntry:
    return AuditEntry(action, occurred_at, actor_id, {"retrieval_id": str(retrieval_id), **extra})


def query_event(
    action: AuditAction,
    occurred_at: datetime,
    *,
    actor_id: UUID,
    query_id: UUID,
    **extra: AuditDetailValue,
) -> AuditEntry:
    return AuditEntry(action, occurred_at, actor_id, {"query_id": str(query_id), **extra})


def calculation_event(
    action: AuditAction,
    occurred_at: datetime,
    *,
    actor_id: UUID,
    calculation_id: UUID,
    **extra: AuditDetailValue,
) -> AuditEntry:
    return AuditEntry(
        action, occurred_at, actor_id, {"calculation_id": str(calculation_id), **extra}
    )
