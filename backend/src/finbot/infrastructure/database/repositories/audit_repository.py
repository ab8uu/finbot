from __future__ import annotations

from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from finbot.domain.models.audit import AuditEntry
from finbot.infrastructure.database.tables.audit_log_entry import AuditLogEntry


class SqlAuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record(self, entry: AuditEntry) -> None:
        self._session.add(
            AuditLogEntry(
                entry_id=uuid4(),
                actor_id=entry.actor_id,
                action=entry.action.value,
                details=dict(entry.details),
                timestamp=entry.occurred_at,
            )
        )
        await self._session.flush()
