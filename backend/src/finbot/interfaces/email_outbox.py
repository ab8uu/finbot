"""Contract for sending transactional email without blocking the request.

Messages are queued, not sent inline: SMTP latency must never change how long a
request takes, because UC-01 requires the existing-email path and the new-email
path to be indistinguishable, response time included.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class EmailKind(StrEnum):
    """Every transactional email FinBot sends in the 40% milestone."""

    VERIFY_EMAIL = "verify_email"
    PASSWORD_RESET = "password_reset"  # noqa: S105 - an email kind, not a secret
    EXISTING_ACCOUNT_NOTICE = "existing_account_notice"
    PASSWORD_CHANGED = "password_changed"  # noqa: S105 - an email kind, not a secret
    EMAIL_CHANGED_NOTICE = "email_changed_notice"
    ACCOUNT_CLOSED = "account_closed"
    RULE_VERSION_BLOCKED = "rule_version_blocked"


@dataclass(frozen=True, slots=True)
class OutboundEmail:
    """A message to queue. ``link`` already carries any token, in a URL fragment.

    ``details`` is operator-facing text for an alert (never user data).
    """

    kind: EmailKind
    recipient: str
    recipient_name: str
    link: str | None = None
    details: str | None = None


class IEmailOutbox(Protocol):
    """Queues transactional email for the background worker."""

    async def enqueue(self, message: OutboundEmail) -> None:
        """Hand the message to the queue; delivery and retries happen elsewhere."""
        ...
