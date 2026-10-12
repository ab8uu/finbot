"""``audit_log_entries`` (brief section 7). Append-only, enforced by a trigger.

``actor_id`` references users with NO cascade: audit records must outlive the
account they describe (SRS section 4.9). ``action`` is text rather than a
database enum because the vocabulary grows every milestone, and an enum would
turn each new action into a schema migration.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from finbot.infrastructure.database.base import Base, CreatedAtMixin

ACTION_MAX_LENGTH = 64


class AuditLogEntry(CreatedAtMixin, Base):
    """One recorded event."""

    __tablename__ = "audit_log_entries"
    __table_args__ = (
        Index("ix_audit_log_entries_actor_id_timestamp", "actor_id", "timestamp"),
        Index("ix_audit_log_entries_action", "action"),
    )

    entry_id: Mapped[UUID] = mapped_column(primary_key=True)
    actor_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.user_id"))
    action: Mapped[str] = mapped_column(String(ACTION_MAX_LENGTH), nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default="{}")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
