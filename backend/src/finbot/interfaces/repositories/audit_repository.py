from __future__ import annotations

from typing import Protocol

from finbot.domain.models.audit import AuditEntry


class IAuditRepository(Protocol):
    async def record(self, entry: AuditEntry) -> None: ...
