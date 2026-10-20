"""Background job: deliver one transactional email, retrying on failure.

A failed delivery is retried with growing back-off up to ``MAX_ATTEMPTS``, so
a mail server outage delays an email rather than losing it. Logs carry the
message kind and attempt only - never the recipient's address.
"""

from __future__ import annotations

from typing import Any, Protocol

from arq import Retry

from finbot.infrastructure.email.smtp_sender import EmailDeliveryError
from finbot.infrastructure.logging import get_logger
from finbot.interfaces.email_outbox import EmailKind, OutboundEmail

MAX_ATTEMPTS = 5
RETRY_BASE_SECONDS = 10
EMAIL_SENDER_CONTEXT_KEY = "email_sender"

_logger = get_logger(__name__)


class EmailSender(Protocol):
    """What the job needs from the SMTP layer; tests pass a fake."""

    async def send(self, message: OutboundEmail) -> None:
        """Deliver one message or raise ``EmailDeliveryError``."""
        ...


def retry_delay_seconds(attempt: int) -> int:
    """Linear back-off: 10s, 20s, 30s, 40s between the five attempts."""
    return RETRY_BASE_SECONDS * attempt


async def send_transactional_email(ctx: dict[Any, Any], payload: dict[str, Any]) -> None:
    """ARQ entry point. ``payload`` is an ``OutboundEmail`` as plain data."""
    message = OutboundEmail(
        kind=EmailKind(payload["kind"]),
        recipient=str(payload["recipient"]),
        recipient_name=str(payload["recipient_name"]),
        link=payload.get("link"),
        details=payload.get("details"),
    )
    sender: EmailSender = ctx[EMAIL_SENDER_CONTEXT_KEY]
    attempt = int(ctx.get("job_try", 1))
    try:
        await sender.send(message)
    except EmailDeliveryError as error:
        gives_up = attempt >= MAX_ATTEMPTS
        _logger.warning(
            "email_delivery_failed",
            kind=message.kind.value,
            attempt=attempt,
            gives_up=gives_up,
            reason=str(error),
        )
        if gives_up:
            raise
        raise Retry(defer=retry_delay_seconds(attempt)) from error
    _logger.info("email_delivered", kind=message.kind.value, attempt=attempt)
