from __future__ import annotations

from contextlib import nullcontext
from dataclasses import asdict
from typing import Any

import pytest
from arq import Retry

from finbot.infrastructure.email.smtp_sender import EmailDeliveryError
from finbot.infrastructure.logging import configure_logging
from finbot.interfaces.email_outbox import EmailKind, OutboundEmail
from finbot.jobs.tasks.email import (
    EMAIL_SENDER_CONTEXT_KEY,
    MAX_ATTEMPTS,
    retry_delay_seconds,
    send_transactional_email,
)

MESSAGE = OutboundEmail(
    kind=EmailKind.VERIFY_EMAIL,
    recipient="areeb@example.com",
    recipient_name="Areeb",
    link="http://localhost:5173/verify-email#token=t",
)


class RecordingSender:
    def __init__(self, failure: Exception | None = None) -> None:
        self.sent: list[OutboundEmail] = []
        self._failure = failure

    async def send(self, message: OutboundEmail) -> None:
        if self._failure is not None:
            raise self._failure
        self.sent.append(message)


def _ctx(sender: RecordingSender, attempt: int = 1) -> dict[Any, Any]:
    return {EMAIL_SENDER_CONTEXT_KEY: sender, "job_try": attempt}


async def test_payload_is_rebuilt_into_the_original_message() -> None:
    sender = RecordingSender()

    await send_transactional_email(_ctx(sender), asdict(MESSAGE))

    assert sender.sent == [MESSAGE]


async def test_failed_delivery_is_retried_with_growing_delay() -> None:
    sender = RecordingSender(EmailDeliveryError("SMTP delivery failed (ConnectionErrors)"))

    with pytest.raises(Retry) as raised:
        await send_transactional_email(_ctx(sender, attempt=2), asdict(MESSAGE))

    assert raised.value.defer_score == retry_delay_seconds(2) * 1000


async def test_last_attempt_gives_up_with_the_delivery_error() -> None:
    sender = RecordingSender(EmailDeliveryError("SMTP delivery failed"))

    with pytest.raises(EmailDeliveryError):
        await send_transactional_email(_ctx(sender, attempt=MAX_ATTEMPTS), asdict(MESSAGE))


async def test_unexpected_errors_are_not_retried() -> None:
    sender = RecordingSender(KeyError("bug"))

    with pytest.raises(KeyError):
        await send_transactional_email(_ctx(sender), asdict(MESSAGE))


def test_retry_delay_grows_with_each_attempt() -> None:
    delays = [retry_delay_seconds(attempt) for attempt in range(1, MAX_ATTEMPTS)]

    assert delays == sorted(delays)
    assert len(set(delays)) == len(delays)


@pytest.mark.parametrize("fails", [False, True])
async def test_logs_never_contain_the_recipient(
    fails: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging(level="DEBUG", renders_json=True)
    sender = RecordingSender(EmailDeliveryError("SMTP delivery failed") if fails else None)

    with pytest.raises((Retry, EmailDeliveryError)) if fails else nullcontext():
        await send_transactional_email(_ctx(sender), asdict(MESSAGE))

    output = capsys.readouterr().out
    assert "email_deliver" in output
    assert "areeb@example.com" not in output
    assert "Areeb" not in output
    assert "#token=" not in output
