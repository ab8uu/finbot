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
    SCHEMA = "schema"
    OBJECT = "object"


@dataclass(frozen=True, slots=True)
class EndpointOptions:
    json_mode: JsonMode = JsonMode.SCHEMA
    max_tokens_field: str = "max_tokens"
    send_temperature: bool = True
    strict_schema: bool = False
    extra_body: Mapping[str, Any] = field(default_factory=dict)


class OpenAiCompatibleLlmService:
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
        self._model = model
        self._options = options or EndpointOptions()
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = client or httpx.AsyncClient(
            base_url=base_url, timeout=REQUEST_TIMEOUT_SECONDS, headers=headers
        )
        self._sleep = sleep

    async def close(self) -> None:
        await self._client.aclose()

    async def complete(
        self,
        prompt: str,
        *,
        max_tokens: int,
        temperature: float,
        response_schema: Mapping[str, Any] | None = None,
    ) -> LlmResponse:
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
    strict: dict[str, Any] = dict(schema)
    if strict.get("type") == "object":
        properties = {k: strict_schema(v) for k, v in strict.get("properties", {}).items()}
        strict["properties"] = properties
        strict["required"] = list(properties)
        strict["additionalProperties"] = False
    if isinstance(strict.get("items"), Mapping):
        strict["items"] = strict_schema(strict["items"])
    return strict
