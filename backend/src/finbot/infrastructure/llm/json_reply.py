from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from finbot.interfaces.llm_service import LlmUnavailableError


def parse_object(text: str) -> Mapping[str, Any]:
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
