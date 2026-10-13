"""Email leaves through the real queue, the real worker and a real SMTP server."""

from __future__ import annotations

import email
from dataclasses import dataclass
from email.message import EmailMessage
from email.policy import default as default_policy
from uuid import UUID

import httpx
import pytest
from arq.connections import RedisSettings
from arq.worker import create_worker

from finbot.infrastructure.email.arq_outbox import ArqEmailOutbox
from finbot.infrastructure.email.smtp_sender import SmtpEmailSender, SmtpSettings
from finbot.interfaces.email_outbox import EmailKind, OutboundEmail
from finbot.jobs.worker import build_worker_settings
from finbot.orchestration.ingestion_runner import RunResult
from tests.integration.conftest import MailHog

pytestmark = pytest.mark.integration

LINK = "http://localhost:5173/verify-email#token=integration-token"
MESSAGE = OutboundEmail(
    kind=EmailKind.VERIFY_EMAIL, recipient="areeb@example.com", recipient_name="Areeb", link=LINK
)


@dataclass(frozen=True, slots=True)
class Received:
    recipient: str
    subject: str
    body: str


@pytest.fixture
async def inbox(mailhog: MailHog) -> MailHog:
    async with httpx.AsyncClient(base_url=mailhog.api_url) as client:
        await client.delete("/api/v1/messages")
    return mailhog


async def _received(mailhog: MailHog) -> list[Received]:
    async with httpx.AsyncClient(base_url=mailhog.api_url) as client:
        response = await client.get("/api/v2/messages")
    received = []
    for item in response.json()["items"]:
        parsed = email.message_from_string(item["Raw"]["Data"], policy=default_policy)
        assert isinstance(parsed, EmailMessage)
        body = parsed.get_body(preferencelist=("plain",))
        assert body is not None
        (recipient,) = parsed["To"].addresses
        received.append(Received(recipient.addr_spec, str(parsed["Subject"]), body.get_content()))
    return received


class _NoDocuments:
    """This test delivers email only; the ingestion runner is never called."""

    async def run(self, job_id: UUID) -> RunResult:
        raise AssertionError("no documents in this test")

    async def stalled_job_ids(self) -> list[UUID]:
        return []


def _sender(mailhog: MailHog) -> SmtpEmailSender:
    return SmtpEmailSender(
        SmtpSettings(
            host=mailhog.smtp_host,
            port=mailhog.smtp_port,
            from_address="no-reply@example.com",
            from_name="FinBot",
            use_starttls=False,
        )
    )


async def test_sender_delivers_a_plain_text_message(inbox: MailHog) -> None:
    await _sender(inbox).send(MESSAGE)

    (received,) = await _received(inbox)
    assert received.recipient == "areeb@example.com"
    assert received.subject == "Confirm your FinBot email address"
    assert LINK in received.body


async def test_queued_message_is_delivered_by_the_worker(inbox: MailHog, redis_url: str) -> None:
    outbox = ArqEmailOutbox(RedisSettings.from_dsn(redis_url))
    await outbox.enqueue(MESSAGE)
    await outbox.close()

    worker = create_worker(
        build_worker_settings(
            redis_url, email_sender=_sender(inbox), ingestion_runner=_NoDocuments()
        ),
        burst=True,
        poll_delay=0.1,
        handle_signals=False,
    )
    try:
        await worker.main()
    finally:
        # Not worker.close(): it raises SIGUSR1, which Windows lacks, before releasing
        # the pool. Releasing the pool is all a burst-mode worker needs.
        await worker.pool.aclose()

    assert worker.jobs_complete == 1
    (received,) = await _received(inbox)
    assert LINK in received.body
