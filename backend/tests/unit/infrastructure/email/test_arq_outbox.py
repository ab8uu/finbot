from __future__ import annotations

from typing import Any

import pytest
from arq.connections import RedisSettings
from redis.exceptions import ConnectionError as RedisConnectionError

from finbot.domain.exceptions import ServiceUnavailableError
from finbot.infrastructure.email import arq_outbox
from finbot.infrastructure.email.arq_outbox import SEND_EMAIL_JOB, ArqEmailOutbox
from finbot.interfaces.email_outbox import EmailKind, OutboundEmail

MESSAGE = OutboundEmail(
    kind=EmailKind.PASSWORD_RESET,
    recipient="areeb@example.com",
    recipient_name="Areeb",
    link="http://localhost:5173/reset-password#token=t",
)


class FakeQueue:
    def __init__(self, *, fails: bool = False) -> None:
        self.jobs: list[tuple[str, tuple[object, ...]]] = []
        self.closed = False
        self._fails = fails

    async def enqueue_job(self, function: str, *args: object) -> None:
        if self._fails:
            raise RedisConnectionError("simulated outage")
        self.jobs.append((function, args))

    async def aclose(self) -> None:
        self.closed = True


@pytest.fixture
def pools_opened(monkeypatch: pytest.MonkeyPatch) -> list[FakeQueue]:
    opened: list[FakeQueue] = []

    async def fake_create_pool(_settings: RedisSettings) -> FakeQueue:
        opened.append(FakeQueue())
        return opened[-1]

    monkeypatch.setattr(arq_outbox, "create_pool", fake_create_pool)
    return opened


async def test_enqueue_queues_the_message_as_plain_data(pools_opened: list[FakeQueue]) -> None:
    await ArqEmailOutbox(RedisSettings()).enqueue(MESSAGE)

    (job,) = pools_opened[0].jobs
    payload: dict[str, Any] = {
        "kind": "password_reset",
        "recipient": "areeb@example.com",
        "recipient_name": "Areeb",
        "link": MESSAGE.link,
        "details": None,
    }
    assert job == (SEND_EMAIL_JOB, (payload,))


async def test_pool_is_opened_once_and_reused(pools_opened: list[FakeQueue]) -> None:
    outbox = ArqEmailOutbox(RedisSettings())

    await outbox.enqueue(MESSAGE)
    await outbox.enqueue(MESSAGE)

    assert len(pools_opened) == 1
    assert len(pools_opened[0].jobs) == 2


async def test_close_releases_the_pool(pools_opened: list[FakeQueue]) -> None:
    outbox = ArqEmailOutbox(RedisSettings())
    await outbox.enqueue(MESSAGE)

    await outbox.close()
    await outbox.close()

    assert pools_opened[0].closed is True


async def test_close_before_first_use_does_nothing(pools_opened: list[FakeQueue]) -> None:
    await ArqEmailOutbox(RedisSettings()).close()

    assert pools_opened == []


async def test_redis_failure_becomes_service_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    async def failing_pool(_settings: RedisSettings) -> FakeQueue:
        return FakeQueue(fails=True)

    monkeypatch.setattr(arq_outbox, "create_pool", failing_pool)

    with pytest.raises(ServiceUnavailableError):
        await ArqEmailOutbox(RedisSettings()).enqueue(MESSAGE)


async def test_unreachable_redis_becomes_service_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def unreachable(_settings: RedisSettings) -> FakeQueue:
        raise OSError("connection refused")

    monkeypatch.setattr(arq_outbox, "create_pool", unreachable)

    with pytest.raises(ServiceUnavailableError):
        await ArqEmailOutbox(RedisSettings()).enqueue(MESSAGE)
