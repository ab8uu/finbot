"""ILlmService on Claude through Anthropic's own Messages API (the official SDK).

Anthropic's OpenAI-compatible endpoint cannot set Claude's ``effort``, so
every call there thinks at the model's default depth (``high`` on Sonnet
5.5). FinBot's calls - rewrite a question, draft from cited law, answer
verification questions, cross-check claims - are short structured tasks,
and most of a reply's time was thinking and output. Here ``effort`` is set
per deployment, the reply is constrained to the JSON schema by the API
(``output_config.format``), and a request a safety classifier declines is
re-run server-side on Anthropic's recommended fallback model
(``fallbacks: "default"``) instead of failing.

No temperature is sent: Sonnet 5.5 accepts only its default. The SDK
retries rate limits, overloads and dropped connections itself; anything it
cannot recover from, a refusal the fallback also declines, or an unreadable
reply is ``LlmUnavailableError``, and the caller shows evidence only (UC-10
E2.4).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any, Literal

import anthropic
import structlog
from anthropic import AsyncAnthropic
from anthropic.types.beta import BetaMessage, BetaOutputConfigParam

from finbot.infrastructure.llm.json_reply import parse_object
from finbot.infrastructure.llm.openai_compatible_llm_service import strict_schema
from finbot.interfaces.llm_service import LlmResponse, LlmUnavailableError

Effort = Literal["low", "medium", "high", "xhigh", "max"]
REQUEST_TIMEOUT_SECONDS = 120.0
MAX_RETRIES = 3
FALLBACK_BETA = "server-side-fallback-2026-07-01"

_logger = structlog.get_logger(__name__)


class AnthropicLlmService:
    """One client per process."""

    def __init__(
        self,
        model: str,
        *,
        api_key: str,
        effort: Effort,
        base_url: str | None = None,
        client: AsyncAnthropic | None = None,
    ) -> None:
        """``effort`` is how deeply Claude thinks before each reply."""
        self._model = model
        self._effort = effort
        self._client = client or AsyncAnthropic(
            api_key=api_key,
            base_url=base_url,
            timeout=REQUEST_TIMEOUT_SECONDS,
            max_retries=MAX_RETRIES,
        )

    async def close(self) -> None:
        """Release the connection pool."""
        await self._client.close()

    async def complete(
        self,
        prompt: str,
        *,
        max_tokens: int,
        temperature: float,
        response_schema: Mapping[str, Any] | None = None,
    ) -> LlmResponse:
        """One message; ``temperature`` is not sent (the model takes only its default)."""
        del temperature
        output_config: BetaOutputConfigParam = {"effort": self._effort}
        if response_schema is not None:
            output_config["format"] = {
                "type": "json_schema",
                "schema": strict_schema(response_schema),
            }
        try:
            message = await self._client.beta.messages.create(
                model=self._model,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
                output_config=output_config,
                betas=[FALLBACK_BETA],
                fallbacks="default",
            )
        except anthropic.APIStatusError as error:
            # The API's own message holds no prompt text, and says what to fix.
            _logger.warning(
                "llm_request_refused",
                model=self._model,
                code=error.status_code,
                reason=str(error.message)[:300],
            )
            raise LlmUnavailableError(f"{self._model} did not answer") from None
        except anthropic.APIError as error:
            _logger.warning("llm_unreachable", model=self._model, error=type(error).__name__)
            raise LlmUnavailableError(f"{self._model} did not answer") from None
        return self._reply(message, parse=response_schema is not None)

    def _reply(self, message: BetaMessage, *, parse: bool) -> LlmResponse:
        if message.stop_reason == "refusal":
            category = getattr(message.stop_details, "category", None)
            _logger.warning("llm_refused", model=message.model, category=category)
            raise LlmUnavailableError(f"{self._model} declined")
        if message.stop_reason == "max_tokens":
            _logger.warning("llm_reply_truncated", model=message.model)
        if message.model != self._model:
            _logger.info("llm_fallback_served", requested=self._model, served=message.model)
        text = "".join(block.text for block in message.content if block.type == "text")
        try:
            data = parse_object(text) if parse else None
        except (ValueError, json.JSONDecodeError):
            raise LlmUnavailableError(f"{self._model} replied with unreadable JSON") from None
        return LlmResponse(
            text=text,
            model=message.model,
            data=data,
            input_tokens=int(message.usage.input_tokens or 0),
            output_tokens=int(message.usage.output_tokens or 0),
        )
