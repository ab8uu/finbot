"""ILlmService on Google's Gemini API, through the official ``google-genai`` SDK.

FinBot runs on the free tier (docs/decisions.md, M5), whose limits shape this
adapter:

* **Pacing.** Each model allows a fixed number of requests a minute, so no
  more than ``requests_per_minute`` calls to one model start in any sixty
  seconds. A question's three or four calls go out at once; only a burst
  beyond the limit waits. (Spacing every call evenly, as first built, made
  a question wait up to 4 s before each call after its first.)
* **A chain of models.** Each model has its own daily quota. The first model
  is used until it runs out for the day, then the next; a model that is out
  of quota is skipped until the quota resets (midnight Pacific time).
* **Retries.** A per-minute limit waits as long as the API asks, a busy model
  (500/503) is retried with back-off, and only then is the next model tried.

When every model has failed, ``LlmUnavailableError`` is raised and the caller
shows evidence only (UC-10 E2.4). Prompts are logged by length, never by
content.
"""

from __future__ import annotations

import asyncio
import time
from collections import deque
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from google import genai
from google.genai import errors, types

from finbot.infrastructure.llm.json_reply import parse_object
from finbot.interfaces.llm_service import LlmResponse, LlmUnavailableError

DEFAULT_REQUESTS_PER_MINUTE = 15
REQUEST_TIMEOUT_MS = 60_000
MAX_ATTEMPTS_PER_MODEL = 3
WINDOW_SECONDS = 60.0
# The longest a per-minute limit may make one call wait before the next model is tried.
MAX_RATE_WAIT_SECONDS = 30.0
# Free-tier daily quotas reset at midnight Pacific time; 08:00 UTC is midnight PST.
QUOTA_RESET_HOUR_UTC = 8

_logger = structlog.get_logger(__name__)
Sleep = Callable[[float], Awaitable[None]]


@dataclass
class _ModelState:
    name: str
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    # When each call of the last minute started, oldest first.
    recent: deque[float] = field(default_factory=deque)
    exhausted_until: datetime | None = None


class GeminiLlmService:
    """One instance per process; calls to each model are serialised and paced."""

    def __init__(
        self,
        api_key: str,
        models: Sequence[str],
        *,
        requests_per_minute: int = DEFAULT_REQUESTS_PER_MINUTE,
        client: Any = None,  # noqa: ANN401 - a genai.Client, or a test double with its shape
        sleep: Sleep = asyncio.sleep,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        """``models`` in order of preference; the first is used until its quota runs out."""
        if not models:
            raise ValueError("at least one Gemini model is needed")
        self._client = client or genai.Client(
            api_key=api_key, http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS)
        )
        self._models = [_ModelState(name) for name in models]
        self._interval = 60.0 / requests_per_minute
        self._per_minute = requests_per_minute
        self._sleep = sleep
        self._now = now
        self._monotonic = monotonic

    async def complete(
        self,
        prompt: str,
        *,
        max_tokens: int,
        temperature: float,
        response_schema: Mapping[str, Any] | None = None,
    ) -> LlmResponse:
        """Try each model in turn; raise ``LlmUnavailableError`` when none can answer."""
        config = types.GenerateContentConfig(
            temperature=temperature,
            max_output_tokens=max_tokens,
            response_mime_type="application/json" if response_schema else None,
            response_json_schema=dict(response_schema) if response_schema else None,
        )
        for state in self._models:
            if state.exhausted_until is not None and self._now() < state.exhausted_until:
                continue
            response = await self._try(state, prompt, config, parse=response_schema is not None)
            if response is not None:
                return response
        raise LlmUnavailableError("every Gemini model is unavailable or out of quota")

    async def _pace(self, state: _ModelState) -> None:
        """Wait, if need be, until a call fits inside the per-minute limit; then count it."""
        while state.recent and state.recent[0] <= self._monotonic() - WINDOW_SECONDS:
            state.recent.popleft()
        if len(state.recent) >= self._per_minute:
            await self._sleep(state.recent[0] + WINDOW_SECONDS - self._monotonic())
            state.recent.popleft()
        state.recent.append(self._monotonic())

    async def _try(
        self, state: _ModelState, prompt: str, config: types.GenerateContentConfig, *, parse: bool
    ) -> LlmResponse | None:
        for attempt in range(1, MAX_ATTEMPTS_PER_MODEL + 1):
            async with state.lock:
                await self._pace(state)
                try:
                    reply = await self._client.aio.models.generate_content(
                        model=state.name, contents=prompt, config=config
                    )
                except errors.APIError as error:
                    delay = self._handle(state, error, attempt)
                    if delay is None:
                        return None
                    await self._sleep(delay)
                    continue
                except (OSError, TimeoutError) as error:
                    _logger.warning("llm_unreachable", model=state.name, error=type(error).__name__)
                    await self._sleep(2.0 * attempt)
                    continue
            try:
                return self._response(state.name, reply, parse=parse)
            except LlmUnavailableError:
                _logger.warning("llm_reply_unreadable", model=state.name)
                return None
        return None

    def _handle(self, state: _ModelState, error: errors.APIError, attempt: int) -> float | None:
        """Seconds to wait before retrying this model, or None to move to the next one."""
        quotas = _quota_ids(error.details)
        _logger.warning("llm_call_failed", model=state.name, code=error.code, quotas=quotas)
        if error.code == 429:  # noqa: PLR2004 - HTTP Too Many Requests
            if quotas and all("PerDay" in quota for quota in quotas):
                state.exhausted_until = _next_reset(self._now())
                _logger.warning("llm_daily_quota_exhausted", model=state.name)
                return None
            delay = _retry_delay(error.details) or self._interval
            return (
                delay
                if delay <= MAX_RATE_WAIT_SECONDS and attempt < MAX_ATTEMPTS_PER_MODEL
                else None
            )
        if error.code >= 500 and attempt < MAX_ATTEMPTS_PER_MODEL:  # noqa: PLR2004 - server errors
            return 2.0**attempt
        return None

    def _response(self, model: str, reply: Any, *, parse: bool) -> LlmResponse:  # noqa: ANN401
        text = reply.text or ""
        usage = getattr(reply, "usage_metadata", None)
        return LlmResponse(
            text=text,
            model=model,
            data=parse_object(text) if parse else None,
            input_tokens=int(getattr(usage, "prompt_token_count", 0) or 0),
            output_tokens=int(getattr(usage, "candidates_token_count", 0) or 0),
        )


def _quota_ids(details: Any) -> list[str]:  # noqa: ANN401 - the API's error JSON
    error = details.get("error", details) if isinstance(details, dict) else {}
    return [
        violation.get("quotaId", "")
        for detail in error.get("details", [])
        if isinstance(detail, dict)
        for violation in detail.get("violations", [])
    ]


def _retry_delay(details: Any) -> float | None:  # noqa: ANN401 - the API's error JSON
    error = details.get("error", details) if isinstance(details, dict) else {}
    for detail in error.get("details", []):
        if isinstance(detail, dict) and "retryDelay" in detail:
            try:
                return float(str(detail["retryDelay"]).rstrip("s"))
            except ValueError:
                return None
    return None


def _next_reset(now: datetime) -> datetime:
    reset = now.replace(hour=QUOTA_RESET_HOUR_UTC, minute=0, second=0, microsecond=0)
    return reset if reset > now else reset + timedelta(days=1)
