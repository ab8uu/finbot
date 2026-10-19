"""Reading a JSON object out of a model's reply.

A model asked for JSON sometimes wraps it in a code fence or a sentence; the
object inside is still what was asked for. Anything else is unreadable, and
the caller treats an unreadable reply like an unavailable model.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from finbot.interfaces.llm_service import LlmUnavailableError


def parse_object(text: str) -> Mapping[str, Any]:
    """The JSON object in ``text``, or ``LlmUnavailableError``."""
    candidates = [text]
    start, end = text.find("{"), text.rfind("}")
    if 0 <= start < end:
        candidates.append(text[start : end + 1])
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed
    raise LlmUnavailableError("the model's reply was not a JSON object")
