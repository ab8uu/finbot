"""Contract for the language model (brief section 8): the only way any code reaches one.

The model drafts prose and checks prose; it never produces a figure (R2) and
its output never reaches a user unverified (R3). Every prompt passed here is
built from masked text and public law only - the PII masker runs before the
first outbound call (brief section 8, SRS 2.5 constraint 5).

When a schema is given, the reply must be a JSON object matching it; the
parsed object is returned as ``data``. A model that cannot be reached, is out
of quota or replies with something unreadable raises ``LlmUnavailableError``,
which callers turn into the evidence-only outcome (UC-10 E2.4).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol


class LlmUnavailableError(Exception):
    """No model could answer: unreachable, out of quota, or the reply was unreadable."""


@dataclass(frozen=True, slots=True)
class LlmResponse:
    """What the model said, and which model said it."""

    text: str
    model: str
    data: Mapping[str, Any] | None = None
    input_tokens: int = 0
    output_tokens: int = 0


class ILlmService(Protocol):
    """A text-in, text-out model call."""

    async def complete(
        self,
        prompt: str,
        *,
        max_tokens: int,
        temperature: float,
        response_schema: Mapping[str, Any] | None = None,
    ) -> LlmResponse:
        """One completion; with ``response_schema`` the reply is parsed into ``data``."""
        ...
