"""ILlmService for a deployment with no model configured: every call is unavailable.

Questions are then answered with the retrieved evidence alone (UC-10 E2.4)
and calculations shown unexplained, exactly as when a configured model is
down - FinBot degrades, it does not stop.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from finbot.interfaces.llm_service import LlmResponse, LlmUnavailableError


class UnconfiguredLlmService:
    """Raises ``LlmUnavailableError`` naming what is missing."""

    def __init__(self, reason: str) -> None:
        """``reason`` says which setting is missing, for the logs."""
        self._reason = reason

    async def complete(
        self,
        prompt: str,
        *,
        max_tokens: int,
        temperature: float,
        response_schema: Mapping[str, Any] | None = None,
    ) -> LlmResponse:
        """Never answers."""
        raise LlmUnavailableError(self._reason)
