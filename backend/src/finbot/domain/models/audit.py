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
