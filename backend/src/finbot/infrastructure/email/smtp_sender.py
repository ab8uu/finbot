"""SMTP delivery with fastapi-mail (brief section 3.1), used only by the worker.

Locally the SMTP host is MailHog, which accepts everything and delivers
nothing, so no real email ever leaves a development machine.
"""

from __future__ import annotations

from dataclasses import dataclass

from aiosmtplib import SMTPException
from fastapi_mail import ConnectionConfig, FastMail, MessageSchema, MessageType
from fastapi_mail.errors import ConnectionErrors
from pydantic import SecretStr

from finbot.infrastructure.email.templates import render_email
from finbot.interfaces.email_outbox import OutboundEmail

SMTP_TIMEOUT_SECONDS = 30


class EmailDeliveryError(Exception):
    """The mail server could not take the message; worth retrying later.

    The SMTP library's own messages can quote the recipient's address, so the
    original error is deliberately not chained into this one.
    """


@dataclass(frozen=True, slots=True)
class SmtpSettings:
    """Connection details, decoupled from the application's Settings object."""

    host: str
    port: int
    from_address: str
    from_name: str
    use_starttls: bool
    username: str | None = None
    password: SecretStr | None = None


class SmtpEmailSender:
    """Renders and sends one message per call."""

    def __init__(self, settings: SmtpSettings) -> None:
        """Credentials are used only when both a username and password are configured."""
        uses_credentials = settings.username is not None and settings.password is not None
        self._mail = FastMail(
            ConnectionConfig(
                MAIL_USERNAME=settings.username or "",
                MAIL_PASSWORD=settings.password or SecretStr(""),
                MAIL_FROM=settings.from_address,
                MAIL_FROM_NAME=settings.from_name,
                MAIL_PORT=settings.port,
                MAIL_SERVER=settings.host,
                MAIL_STARTTLS=settings.use_starttls,
                MAIL_SSL_TLS=False,
                USE_CREDENTIALS=uses_credentials,
                VALIDATE_CERTS=settings.use_starttls,
                TIMEOUT=SMTP_TIMEOUT_SECONDS,
            )
        )

    async def send(self, message: OutboundEmail) -> None:
        """Deliver now, or raise ``EmailDeliveryError`` so the job is retried."""
        rendered = render_email(message)
        try:
            await self._mail.send_message(
                MessageSchema(
                    subject=rendered.subject,
                    recipients=[message.recipient],
                    body=rendered.body,
                    subtype=MessageType.plain,
                )
            )
        except (ConnectionErrors, SMTPException, OSError) as error:
            reason = f"SMTP delivery failed ({type(error).__name__})"
            raise EmailDeliveryError(reason) from None
