"""The vLLM fallback, the recorded replies, and reading JSON out of a reply."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx

from finbot.infrastructure.llm.json_reply import parse_object
from finbot.infrastructure.llm.recorded_llm_service import (
    RecordedLlmService,
    RecordingMode,
    recording_key,
)
from finbot.infrastructure.llm.vllm_llm_service import VllmLlmService
from finbot.interfaces.llm_service import LlmResponse, LlmUnavailableError

SCHEMA = {"type": "object"}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('{"a": 1}', {"a": 1}),
        ('Here it is: {"a": 1} done', {"a": 1}),
        ('```json\n{"a": [1]}\n```', {"a": [1]}),
    ],
)
def test_the_json_object_in_a_reply_is_read(text: str, expected: dict[str, Any]) -> None:
    assert parse_object(text) == expected


@pytest.mark.parametrize("text", ["no json", "[1, 2]", "{broken"])
def test_a_reply_without_a_json_object_is_unreadable(text: str) -> None:
    with pytest.raises(LlmUnavailableError):
        parse_object(text)


@respx.mock
async def test_vllm_is_asked_for_the_schema_and_its_reply_parsed() -> None:
    route = respx.post("http://gpu:8000/v1/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"x": 2}'}}], "usage": {"prompt_tokens": 5}},
        )
    )
    service = VllmLlmService("http://gpu:8000/v1", "qwen")

    response = await service.complete("hi", max_tokens=50, temperature=0.0, response_schema=SCHEMA)
    await service.close()

    sent = json.loads(route.calls.last.request.content)
    assert sent["response_format"]["json_schema"]["schema"] == SCHEMA
    assert sent["chat_template_kwargs"] == {"enable_thinking": False}
    assert (response.data, response.input_tokens) == ({"x": 2}, 5)


@respx.mock
async def test_vllm_down_is_unavailable() -> None:
    respx.post("http://gpu:8000/v1/chat/completions").mock(return_value=httpx.Response(503))
    service = VllmLlmService("http://gpu:8000/v1", "qwen")

    with pytest.raises(LlmUnavailableError):
        await service.complete("hi", max_tokens=50, temperature=0.0)
    await service.close()


class Live:
    def __init__(self) -> None:
        self.calls = 0

    async def complete(
        self,
        prompt: str,
        *,
        max_tokens: int,
        temperature: float,
        response_schema: Mapping[str, Any] | None = None,
    ) -> LlmResponse:
        self.calls += 1
        return LlmResponse(text='{"said": "' + prompt + '"}', model="live")


async def test_recording_asks_once_then_replays_from_the_file(tmp_path: Path) -> None:
    path = tmp_path / "replies.json"
    live = Live()
    recorder = RecordedLlmService(path, mode=RecordingMode.RECORD, delegate=live)

    first = await recorder.complete("q", max_tokens=1, temperature=0.0, response_schema=SCHEMA)
    again = await recorder.complete("q", max_tokens=1, temperature=0.0, response_schema=SCHEMA)
    replayed = await RecordedLlmService(path).complete(
        "q", max_tokens=1, temperature=0.0, response_schema=SCHEMA
    )

    assert live.calls == 1
    assert first.data == again.data == replayed.data == {"said": "q"}
    assert recording_key("q", SCHEMA) in json.loads(path.read_text(encoding="utf-8"))


async def test_replaying_a_prompt_never_recorded_is_unavailable(tmp_path: Path) -> None:
    with pytest.raises(LlmUnavailableError, match="no recorded reply"):
        await RecordedLlmService(tmp_path / "none.json").complete(
            "q", max_tokens=1, temperature=0.0
        )


def test_the_key_changes_with_the_prompt_or_the_schema() -> None:
    assert (
        len({recording_key("a", None), recording_key("b", None), recording_key("a", SCHEMA)}) == 3
    )


def test_recording_needs_a_real_model(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="real model"):
        RecordedLlmService(tmp_path / "x.json", mode=RecordingMode.RECORD)
