"""ILlmService on a vLLM server: the SRS fallback (Table 3.13, local serving of an open model).

vLLM speaks the OpenAI chat-completions protocol, so this is plain HTTP; a
schema is passed as a ``json_schema`` response format, which vLLM enforces
while decoding. Thinking is switched off for models that support it: FinBot's
prompts are short, and thinking under a JSON grammar is slow.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import httpx

from finbot.infrastructure.llm.json_reply import parse_object
from finbot.interfaces.llm_service import LlmResponse, LlmUnavailableError

REQUEST_TIMEOUT_SECONDS = 120.0


class VllmLlmService:
    """One client per process."""

    def __init__(
        self, base_url: str, model: str, *, client: httpx.AsyncClient | None = None
    ) -> None:
        """``base_url`` ends in ``/v1``; ``model`` is the name vLLM serves the model under."""
        self._model = model
        self._client = client or httpx.AsyncClient(
            base_url=base_url, timeout=REQUEST_TIMEOUT_SECONDS
        )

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
        """One chat completion."""
        body: dict[str, Any] = {
            "model": self._model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        if response_schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "reply", "schema": dict(response_schema)},
            }
        try:
            response = await self._client.post("/chat/completions", json=body)
            response.raise_for_status()
            payload = response.json()
            text = payload["choices"][0]["message"].get("content") or ""
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as error:
            raise LlmUnavailableError(f"vLLM did not answer ({type(error).__name__})") from None
        usage = payload.get("usage") or {}
        return LlmResponse(
            text=text,
            model=self._model,
            data=parse_object(text) if response_schema is not None else None,
            input_tokens=int(usage.get("prompt_tokens", 0)),
            output_tokens=int(usage.get("completion_tokens", 0)),
        )
