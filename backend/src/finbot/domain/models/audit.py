"""One audit-log entry. Entries outlive the users they describe (SRS section 4.9)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from finbot.domain.enums import AuditAction

AuditDetailValue = str | int | bool | None | list[str]


@dataclass(frozen=True, slots=True)
class AuditEntry:
    """What happened, to whom, and when.

    ``details`` carries identifiers and reason codes only - never an email
    address, a name, a password or a token - because audit records are kept
    after consent withdrawal and must not become a second copy of user data.
    """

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
    """An audit entry about one document: its id and reason codes, never its content."""
    return AuditEntry(action, occurred_at, actor_id, {"document_id": str(document_id), **extra})


def import_event(
    action: AuditAction,
    occurred_at: datetime,
    *,
    actor_id: UUID,
    import_id: UUID,
    **extra: AuditDetailValue,
) -> AuditEntry:
    """An audit entry about one transaction import: ids, counts and reason codes only."""
    return AuditEntry(action, occurred_at, actor_id, {"import_id": str(import_id), **extra})


def run_event(
    action: AuditAction,
    occurred_at: datetime,
    *,
    actor_id: UUID,
    run_id: UUID,
    **extra: AuditDetailValue,
) -> AuditEntry:
    """An audit entry about one reconciliation run."""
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
    """An audit entry about one finding decision (UC-09 post-condition 3)."""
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
    """An audit entry about one evidence retrieval (UC-12 post-condition 3): ids and dates only."""
    return AuditEntry(action, occurred_at, actor_id, {"retrieval_id": str(retrieval_id), **extra})
