"""Server-side records of issued sessions and single-use email links.

Only a hash of each secret is ever held; the raw value exists in the user's
browser or inbox and nowhere else, so a database leak yields nothing usable.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from finbot.domain.enums import EmailTokenPurpose


@dataclass(frozen=True, slots=True)
class RefreshSession:
    """One refresh token. Rotation revokes it and issues a successor (UC-02 A2.1)."""

    token_id: UUID
    user_id: UUID
    token_hash: str
    issued_at: datetime
    expires_at: datetime
    revoked_at: datetime | None = None

    def is_active(self, now: datetime) -> bool:
        """Usable only if neither revoked nor expired."""
        return self.revoked_at is None and now < self.expires_at


@dataclass(frozen=True, slots=True)
class EmailToken:
    """A single-use, time-limited link sent by email (UC-01 confirmation, UC-02 A1.2)."""

    token_id: UUID
    user_id: UUID
    purpose: EmailTokenPurpose
    token_hash: str
    expires_at: datetime
    consumed_at: datetime | None = None

    def is_usable(self, now: datetime) -> bool:
        """A link works once, and only before it expires."""
        return self.consumed_at is None and now < self.expires_at
