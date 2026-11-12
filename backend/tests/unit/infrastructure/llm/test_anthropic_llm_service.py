"""The native Claude connector: what it sends, and how each kind of reply is read."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

import anthropic
import httpx2 as httpx
import pytest
from anthropic import AsyncAnthropic

from finbot.infrastructure.llm.anthropic_llm_service import FALLBACK_BETA, AnthropicLlmService
from finbot.interfaces.llm_service import LlmUnavailableError

MODEL = "claude-sonnet-5-5"
SCHEMA = {"type": "object", "properties": {"answer": {"type": "string"}}}


def _message(text: str, *, stop: str = "end_turn", model: str = MODEL) -> SimpleNamespace:
    return SimpleNamespace(
        model=model,
        stop_reason=stop,
        stop_details=SimpleNamespace(category="cyber") if stop == "refusal" else None,
        content=[
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text=text),
        ],
        usage=SimpleNamespace(input_tokens=120, output_tokens=30),
    )


class FakeMessages:
    def __init__(self, reply: object) -> None:
        self.reply = reply
        self.sent: dict[str, Any] = {}

    async def create(self, **kwargs: Any) -> object:  # noqa: ANN401
        self.sent = kwargs
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def _service(reply: object) -> tuple[AnthropicLlmService, FakeMessages]:
    messages = FakeMessages(reply)
    client = SimpleNamespace(beta=SimpleNamespace(messages=messages))
    service = AnthropicLlmService(
        MODEL, api_key="test", effort="low", client=cast("AsyncAnthropic", client)
    )
    return service, messages


async def test_a_structured_call_sets_effort_a_strict_schema_and_the_fallback() -> None:
    service, sent = _service(_message('{"answer": "yes"}'))

    reply = await service.complete("Q?", max_tokens=500, temperature=0.0, response_schema=SCHEMA)

    assert (reply.data, reply.input_tokens, reply.output_tokens) == ({"answer": "yes"}, 120, 30)
    request = sent.sent
    assert request["output_config"]["effort"] == "low"
    assert request["output_config"]["format"]["schema"]["additionalProperties"] is False
    assert (request["betas"], request["fallbacks"]) == ([FALLBACK_BETA], "default")
    assert "temperature" not in request


async def test_plain_text_needs_no_format() -> None:
    service, sent = _service(_message("Hello"))

    reply = await service.complete("Hi", max_tokens=50, temperature=0.0)

    assert (reply.text, reply.data, "format" in sent.sent["output_config"]) == (
        "Hello",
        None,
        False,
    )


async def test_a_refusal_the_fallback_also_declined_is_unavailable() -> None:
    service, _ = _service(_message("", stop="refusal"))

    with pytest.raises(LlmUnavailableError):
        await service.complete("Q?", max_tokens=50, temperature=0.0)


async def test_unreadable_json_is_unavailable() -> None:
    service, _ = _service(_message("not json"))

    with pytest.raises(LlmUnavailableError):
        await service.complete("Q?", max_tokens=50, temperature=0.0, response_schema=SCHEMA)


async def test_the_model_that_answered_is_reported() -> None:
    service, _ = _service(_message('{"answer": "x"}', model="claude-opus-5-5"))

    reply = await service.complete("Q?", max_tokens=50, temperature=0.0, response_schema=SCHEMA)

    assert reply.model == "claude-opus-5-5"


@pytest.mark.parametrize(
    "error",
    [
        anthropic.APIConnectionError(request=httpx.Request("POST", "https://x")),
        anthropic.BadRequestError(
            "bad schema",
            response=httpx.Response(400, request=httpx.Request("POST", "https://x")),
            body=None,
        ),
    ],
)
async def test_api_errors_are_unavailable(error: Exception) -> None:
    service, _ = _service(error)

    with pytest.raises(LlmUnavailableError):
        await service.complete("Q?", max_tokens=50, temperature=0.0)
