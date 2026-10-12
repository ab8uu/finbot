"""Persistence contract for the append-only audit log."""

from __future__ import annotations

from typing import Protocol

from finbot.domain.models.audit import AuditEntry


class IAuditRepository(Protocol):
    """Audit entries are only ever appended - never updated, never deleted."""

    async def record(self, entry: AuditEntry) -> None:
        """Append one entry inside the caller's transaction."""
        ...
