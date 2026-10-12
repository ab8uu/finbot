from __future__ import annotations

import pytest

from finbot.infrastructure.email.smtp_sender import (
    EmailDeliveryError,
    SmtpEmailSender,
    SmtpSettings,
)
from finbot.interfaces.email_outbox import EmailKind, OutboundEmail
from tests.network import closed_local_port

MESSAGE = OutboundEmail(
    kind=EmailKind.PASSWORD_CHANGED, recipient="areeb@example.com", recipient_name="Areeb"
)


async def test_unreachable_server_raises_a_retryable_error_without_the_address() -> None:
    sender = SmtpEmailSender(
        SmtpSettings(
            host="127.0.0.1",
            port=closed_local_port(),
            from_address="no-reply@example.com",
            from_name="FinBot",
            use_starttls=False,
        )
    )

    with pytest.raises(EmailDeliveryError) as raised:
        await sender.send(MESSAGE)

    assert "areeb@example.com" not in str(raised.value)
    assert raised.value.__cause__ is None
    assert raised.value.__suppress_context__ is True
