from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from finbot.interfaces.llm_service import LlmResponse, LlmUnavailableError


class UnconfiguredLlmService:
    def __init__(self, reason: str) -> None:
        self._reason = reason

    async def complete(
        self,
        prompt: str,
        *,
        max_tokens: int,
        temperature: float,
        response_schema: Mapping[str, Any] | None = None,
    ) -> LlmResponse:
        raise LlmUnavailableError(self._reason)
