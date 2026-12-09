from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol


class LlmUnavailableError(Exception): ...


@dataclass(frozen=True, slots=True)
class LlmResponse:
    text: str
    model: str
    data: Mapping[str, Any] | None = None
    input_tokens: int = 0
    output_tokens: int = 0


class ILlmService(Protocol):
    async def complete(
        self,
        prompt: str,
        *,
        max_tokens: int,
        temperature: float,
        response_schema: Mapping[str, Any] | None = None,
    ) -> LlmResponse: ...
