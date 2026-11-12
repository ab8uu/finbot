"""ILlmService on any server that speaks OpenAI's chat-completions protocol.

vLLM, OpenAI, Groq, Cerebras, OpenRouter and Alibaba's Qwen (Model Studio)
all accept the same request with small differences, which ``EndpointOptions``
names instead of hiding: whether the server enforces a JSON schema or only
JSON, how output length and temperature are sent, and any provider-specific
fields (such as switching a model's thinking off).

A rate limit (429) or a busy server (5xx) is retried, waiting as long as the
server asks within reason; anything else, or running out of attempts, is
``LlmUnavailableError`` and the caller shows evidence only (UC-10 E2.4).
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

import httpx
import structlog

from finbot.infrastructure.llm.json_reply import parse_object
from finbot.interfaces.llm_service import LlmResponse, LlmUnavailableError

REQUEST_TIMEOUT_SECONDS = 120.0
MAX_ATTEMPTS = 3
MAX_WAIT_SECONDS = 30.0
_RETRYABLE = frozenset({429, 500, 502, 503, 504})

_logger = structlog.get_logger(__name__)
Sleep = Callable[[float], Awaitable[None]]


class JsonMode(StrEnum):
    """How a reply's shape is asked for."""

    # The server constrains decoding to the schema (vLLM, OpenAI, Groq, Cerebras).
    SCHEMA = "schema"
    # The server only guarantees JSON; the schema goes into the prompt.
    OBJECT = "object"


@dataclass(frozen=True, slots=True)
class EndpointOptions:
    """What differs between OpenAI-compatible servers."""

    json_mode: JsonMode = JsonMode.SCHEMA
    # OpenAI's newer models take ``max_completion_tokens``; most others ``max_tokens``.
    max_tokens_field: str = "max_tokens"
    # OpenAI's reasoning models accept only their default temperature.
    send_temperature: bool = True
    # Some servers (Anthropic's) require a strict schema: closed objects, all fields required.
    strict_schema: bool = False
    # Provider-specific fields merged into every request body.
    extra_body: Mapping[str, Any] = field(default_factory=dict)


class OpenAiCompatibleLlmService:
    """One client per process."""

    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        api_key: str | None = None,
        options: EndpointOptions | None = None,
        client: httpx.AsyncClient | None = None,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        """``base_url`` ends in ``/v1`` (or the provider's equivalent)."""
        self._model = model
        self._options = options or EndpointOptions()
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = client or httpx.AsyncClient(
            base_url=base_url, timeout=REQUEST_TIMEOUT_SECONDS, headers=headers
        )
        self._sleep = sleep

    async def close(self) -> None:
        """Release the connection pool."""
        await self._client.aclose()

    async def complete(
        self,
        prompt: str,
        *,
        max_tokens: int,
        temperature: float,
        response_schema: Mapping[str, Any] | None = None,
    ) -> LlmResponse:
        """One chat completion, retried on rate limits and busy servers."""
        body = self._body(prompt, max_tokens, temperature, response_schema)
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = await self._client.post("/chat/completions", json=body)
            except httpx.HTTPError as error:
                _logger.warning("llm_unreachable", model=self._model, error=type(error).__name__)
                if attempt == MAX_ATTEMPTS:
                    break
                await self._sleep(2.0 * attempt)
                continue
            if response.status_code in _RETRYABLE and attempt < MAX_ATTEMPTS:
                wait = _retry_after(response, attempt)
                _logger.warning(
                    "llm_call_failed", model=self._model, code=response.status_code, wait=wait
                )
                if wait > MAX_WAIT_SECONDS:
                    break
                await self._sleep(wait)
                continue
            return self._reply(response, parse=response_schema is not None)
        raise LlmUnavailableError(f"{self._model} did not answer")

    def _body(
        self,
        prompt: str,
        max_tokens: int,
        temperature: float,
        schema: Mapping[str, Any] | None,
    ) -> dict[str, Any]:
        options = self._options
        if schema is not None and options.json_mode is JsonMode.OBJECT:
            prompt = (
                f"{prompt}\n\nReply with one JSON object, and nothing else, matching this"
                f" JSON schema:\n{json.dumps(schema)}"
            )
        body: dict[str, Any] = {
            "model": self._model,
            "messages": [{"role": "user", "content": prompt}],
            options.max_tokens_field: max_tokens,
            **options.extra_body,
        }
        if options.send_temperature:
            body["temperature"] = temperature
        if schema is not None:
            body["response_format"] = (
                {"type": "json_schema", "json_schema": self._json_schema(schema)}
                if options.json_mode is JsonMode.SCHEMA
                else {"type": "json_object"}
            )
        return body

    def _json_schema(self, schema: Mapping[str, Any]) -> dict[str, Any]:
        if not self._options.strict_schema:
            return {"name": "reply", "schema": dict(schema)}
        return {"name": "reply", "schema": strict_schema(schema), "strict": True}

    def _reply(self, response: httpx.Response, *, parse: bool) -> LlmResponse:
        if response.is_error:
            # The server's own error message: it holds no prompt text, and says what to fix.
            _logger.warning(
                "llm_request_refused",
                model=self._model,
                code=response.status_code,
                reason=response.text[:300],
            )
        try:
            response.raise_for_status()
            payload = response.json()
            text = payload["choices"][0]["message"].get("content") or ""
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as error:
            raise LlmUnavailableError(
                f"{self._model} did not answer ({type(error).__name__})"
            ) from None
        if payload["choices"][0].get("finish_reason") == "length":
            _logger.warning("llm_reply_truncated", model=self._model)
        usage = payload.get("usage") or {}
        return LlmResponse(
            text=text,
            model=self._model,
            data=parse_object(text) if parse else None,
            input_tokens=int(usage.get("prompt_tokens", 0) or 0),
            output_tokens=int(usage.get("completion_tokens", 0) or 0),
        )


def _retry_after(response: httpx.Response, attempt: int) -> float:
    header = response.headers.get("retry-after")
    try:
        return float(header) if header else 2.0**attempt
    except ValueError:
        return 2.0**attempt


def strict_schema(schema: Mapping[str, Any]) -> dict[str, Any]:
    """The schema with every object closed and every property required, recursively."""
    strict: dict[str, Any] = dict(schema)
    if strict.get("type") == "object":
        properties = {k: strict_schema(v) for k, v in strict.get("properties", {}).items()}
        strict["properties"] = properties
        strict["required"] = list(properties)
        strict["additionalProperties"] = False
    if isinstance(strict.get("items"), Mapping):
        strict["items"] = strict_schema(strict["items"])
    return strict
