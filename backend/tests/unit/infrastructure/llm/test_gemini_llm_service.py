"""The Gemini adapter: pacing, retries, the model chain and the daily quota - no network."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from google.genai import errors

from finbot.infrastructure.llm.gemini_llm_service import GeminiLlmService
from finbot.interfaces.llm_service import LlmUnavailableError

NOW = datetime(2026, 10, 19, 10, 0, tzinfo=UTC)
SCHEMA = {"type": "object", "properties": {"answer": {"type": "string"}}}


def _reply(text: str) -> SimpleNamespace:
    usage = SimpleNamespace(prompt_token_count=12, candidates_token_count=3)
    return SimpleNamespace(text=text, usage_metadata=usage)


def _quota(quota_id: str, retry: str | None = None) -> errors.ClientError:
    details: list[dict[str, Any]] = [{"violations": [{"quotaId": quota_id}]}]
    if retry:
        details.append({"retryDelay": retry})
    return errors.ClientError(
        429, {"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "details": details}}
    )


class FakeModels:
    def __init__(self, script: dict[str, list[Any]]) -> None:
        self.script = script
        self.calls: list[str] = []

    async def generate_content(self, *, model: str, contents: str, config: Any) -> Any:  # noqa: ANN401
        self.calls.append(model)
        outcome = self.script[model].pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class Clock:
    def __init__(self) -> None:
        self.monotonic = 0.0
        self.now = NOW
        self.slept: list[float] = []

    async def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.monotonic += seconds


def _service(
    script: dict[str, list[Any]], clock: Clock, models: tuple[str, ...] = ("main", "spare")
) -> tuple[GeminiLlmService, FakeModels]:
    fake = FakeModels(script)
    service = GeminiLlmService(
        "key",
        models,
        requests_per_minute=15,
        client=SimpleNamespace(aio=SimpleNamespace(models=fake)),
        sleep=clock.sleep,
        now=lambda: clock.now,
        monotonic=lambda: clock.monotonic,
    )
    return service, fake


async def _ask(service: GeminiLlmService, schema: dict[str, Any] | None = SCHEMA) -> Any:  # noqa: ANN401
    return await service.complete("prompt", max_tokens=100, temperature=0.0, response_schema=schema)


async def test_a_reply_is_parsed_and_reports_its_model_and_tokens() -> None:
    service, _ = _service({"main": [_reply('{"answer": "yes"}')]}, Clock())

    response = await _ask(service)

    assert (response.data, response.model, response.input_tokens) == ({"answer": "yes"}, "main", 12)


async def test_without_a_schema_the_text_is_returned_unparsed() -> None:
    service, _ = _service({"main": [_reply("plain words")]}, Clock())

    response = await _ask(service, schema=None)

    assert (response.text, response.data) == ("plain words", None)


async def test_a_questions_few_calls_go_out_at_once() -> None:
    clock = Clock()
    service, _ = _service({"main": [_reply("{}") for _ in range(4)]}, clock)

    for _ in range(4):
        await _ask(service)

    assert clock.slept == []


async def test_a_burst_beyond_the_per_minute_limit_waits_for_the_oldest_call_to_age_out() -> None:
    clock = Clock()
    service, fake = _service({"main": [_reply("{}") for _ in range(16)]}, clock)

    for _ in range(15):
        await _ask(service)
        clock.monotonic += 1.0
    await _ask(service)

    assert len(fake.calls) == 16
    assert clock.slept == [pytest.approx(45.0)]


async def test_a_per_minute_limit_waits_as_long_as_the_api_asks_then_retries() -> None:
    clock = Clock()
    script = {
        "main": [_quota("GenerateRequestsPerMinutePerProjectPerModel-FreeTier", "7s"), _reply("{}")]
    }
    service, fake = _service(script, clock)

    await _ask(service)

    assert fake.calls == ["main", "main"]
    assert 7.0 in clock.slept


async def test_a_busy_model_is_retried_with_back_off_before_the_next_is_tried() -> None:
    clock = Clock()
    busy = errors.ServerError(503, {"error": {"code": 503, "status": "UNAVAILABLE"}})
    service, fake = _service({"main": [busy, busy, busy], "spare": [_reply("{}")]}, clock)

    response = await _ask(service)

    assert fake.calls == ["main", "main", "main", "spare"]
    assert response.model == "spare"


async def test_a_model_out_of_daily_quota_is_skipped_until_the_quota_resets() -> None:
    clock = Clock()
    script: dict[str, list[Any]] = {
        "main": [_quota("GenerateRequestsPerDayPerProjectPerModel-FreeTier"), _reply("{}")],
        "spare": [_reply("{}"), _reply("{}")],
    }
    service, fake = _service(script, clock)

    first = await _ask(service)
    second = await _ask(service)
    clock.now = datetime(2026, 10, 20, 8, 1, tzinfo=UTC)
    third = await _ask(service)

    assert [first.model, second.model, third.model] == ["spare", "spare", "main"]
    assert fake.calls == ["main", "spare", "spare", "main"]


async def test_an_unreadable_reply_moves_on_to_the_next_model() -> None:
    service, _ = _service(
        {"main": [_reply("not json")], "spare": [_reply('{"answer": "ok"}')]}, Clock()
    )

    response = await _ask(service)

    assert response.data == {"answer": "ok"}


async def test_a_reply_wrapped_in_a_code_fence_is_still_read() -> None:
    service, _ = _service({"main": [_reply('```json\n{"answer": "ok"}\n```')]}, Clock())

    assert (await _ask(service)).data == {"answer": "ok"}


@pytest.mark.parametrize(
    "failure",
    [
        lambda: errors.ClientError(400, {"error": {"code": 400, "status": "INVALID_ARGUMENT"}}),
        lambda: OSError("network down"),
    ],
    ids=["bad-request", "network"],
)
async def test_when_every_model_fails_the_model_is_unavailable(
    failure: Callable[[], Exception],
) -> None:
    service, _ = _service(
        {"main": [failure() for _ in range(3)], "spare": [failure() for _ in range(3)]}, Clock()
    )

    with pytest.raises(LlmUnavailableError):
        await _ask(service)


def test_at_least_one_model_is_required() -> None:
    with pytest.raises(ValueError, match="at least one"):
        GeminiLlmService("key", [], client=object())


class SlowModels:
    """The first model never answers in time; the others answer at once."""

    def __init__(self, slow: str = "main") -> None:
        self.slow = slow
        self.calls: list[str] = []
        self.cancelled = False

    async def generate_content(self, *, model: str, contents: str, config: Any) -> Any:  # noqa: ANN401
        self.calls.append(model)
        if model == self.slow:
            try:
                await asyncio.sleep(60)
            except asyncio.CancelledError:
                self.cancelled = True
                raise
        return _reply(f'{{"from": "{model}"}}')


def _hedging(models: Any, hedge_after: float | None) -> GeminiLlmService:  # noqa: ANN401
    clock = Clock()
    return GeminiLlmService(
        "key",
        ("main", "spare"),
        hedge_after_seconds=hedge_after,
        client=SimpleNamespace(aio=SimpleNamespace(models=models)),
        sleep=clock.sleep,
        now=lambda: clock.now,
        monotonic=lambda: clock.monotonic,
    )


async def test_a_slow_model_is_hedged_onto_the_next_and_the_first_answer_wins() -> None:
    models = SlowModels()

    response = await _ask(_hedging(models, hedge_after=0.01))

    assert (response.model, response.data) == ("spare", {"from": "spare"})
    assert models.calls == ["main", "spare"]
    assert models.cancelled


async def test_a_prompt_answer_is_never_hedged() -> None:
    models = SlowModels(slow="none")

    response = await _ask(_hedging(models, hedge_after=0.01))

    assert (response.model, models.calls) == ("main", ["main"])


async def test_hedging_can_be_turned_off() -> None:
    models = SlowModels(slow="none")

    response = await _ask(_hedging(models, hedge_after=None))

    assert response.model == "main"


async def test_calls_from_different_questions_run_side_by_side() -> None:
    started: list[float] = []
    release = asyncio.Event()

    class Waiting:
        async def generate_content(self, *, model: str, contents: str, config: Any) -> Any:  # noqa: ANN401
            started.append(len(started))
            if len(started) == 2:
                release.set()
            await asyncio.wait_for(release.wait(), timeout=2)
            return _reply("{}")

    service = _hedging(Waiting(), hedge_after=None)

    await asyncio.gather(_ask(service), _ask(service))

    assert len(started) == 2
