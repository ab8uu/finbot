from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from finbot.domain.enums import EmailTokenPurpose


@dataclass(frozen=True, slots=True)
class RefreshSession:
    token_id: UUID
    user_id: UUID
    token_hash: str
    issued_at: datetime
    expires_at: datetime
    revoked_at: datetime | None = None

    def is_active(self, now: datetime) -> bool:
        return self.revoked_at is None and now < self.expires_at


@dataclass(frozen=True, slots=True)
class EmailToken:
    token_id: UUID
    user_id: UUID
    purpose: EmailTokenPurpose
    token_hash: str
    expires_at: datetime
    consumed_at: datetime | None = None

    def is_usable(self, now: datetime) -> bool:
        return self.consumed_at is None and now < self.expires_at
