from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class EmailKind(StrEnum):
    VERIFY_EMAIL = "verify_email"
    PASSWORD_RESET = "password_reset"  # noqa: S105 - an email kind, not a secret
    EXISTING_ACCOUNT_NOTICE = "existing_account_notice"
    PASSWORD_CHANGED = "password_changed"  # noqa: S105 - an email kind, not a secret
    EMAIL_CHANGED_NOTICE = "email_changed_notice"
    ACCOUNT_CLOSED = "account_closed"
    RULE_VERSION_BLOCKED = "rule_version_blocked"


@dataclass(frozen=True, slots=True)
class OutboundEmail:
    kind: EmailKind
    recipient: str
    recipient_name: str
    link: str | None = None
    details: str | None = None


class IEmailOutbox(Protocol):
    async def enqueue(self, message: OutboundEmail) -> None: ...
