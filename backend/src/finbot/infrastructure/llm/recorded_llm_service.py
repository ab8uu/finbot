"""ILlmService that replays answers a real model gave, for repeatable tests (brief section 9).

CI and the end-to-end suite must not call a hosted model: it would need a
key, cost quota, and answer differently from run to run. They also must not
run on invented answers, which would let code pass that real output breaks.
So the real model's replies are recorded once, keyed by a hash of the exact
prompt and schema, and replayed here.

* ``replay`` - answer from the file; a prompt with no recording raises
  ``LlmUnavailableError`` (and logs the key), so a changed prompt shows up
  as a failing test until it is recorded again.
* ``record`` - answer from the file when possible, otherwise ask the real
  model and save its reply. The worker records this way when
  ``FINBOT_LLM_RECORD`` is set, while the end-to-end suite runs once.

Prompts hold masked text and public law only, so a recording holds nothing
personal.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from enum import StrEnum
from pathlib import Path
from typing import Any

import structlog

from finbot.infrastructure.llm.json_reply import parse_object
from finbot.interfaces.llm_service import ILlmService, LlmResponse, LlmUnavailableError

_logger = structlog.get_logger(__name__)


class RecordingMode(StrEnum):
    """Whether a missing recording is an error or a reason to call the real model."""

    REPLAY = "replay"
    RECORD = "record"


def recording_key(prompt: str, response_schema: Mapping[str, Any] | None) -> str:
    """Stable across runs and machines: the prompt and schema, canonically serialised."""
    canonical = json.dumps({"prompt": prompt, "schema": response_schema}, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class RecordedLlmService:
    """Reads the whole file once; in record mode, rewrites it after each new reply."""

    def __init__(
        self,
        path: Path,
        *,
        mode: RecordingMode = RecordingMode.REPLAY,
        delegate: ILlmService | None = None,
    ) -> None:
        """``delegate`` is the real model, required to record."""
        if mode is RecordingMode.RECORD and delegate is None:
            raise ValueError("recording needs a real model to ask")
        self._path = path
        self._mode = mode
        self._delegate = delegate
        self._replies: dict[str, dict[str, str]] = (
            json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        )

    async def complete(
        self,
        prompt: str,
        *,
        max_tokens: int,
        temperature: float,
        response_schema: Mapping[str, Any] | None = None,
    ) -> LlmResponse:
        """The recorded reply for exactly this prompt."""
        key = recording_key(prompt, response_schema)
        recorded = self._replies.get(key)
        if recorded is None:
            if self._mode is RecordingMode.REPLAY or self._delegate is None:
                _logger.error("llm_recording_missing", key=key)
                raise LlmUnavailableError(f"no recorded reply for prompt {key[:12]}")
            live = await self._delegate.complete(
                prompt,
                max_tokens=max_tokens,
                temperature=temperature,
                response_schema=response_schema,
            )
            recorded = {"text": live.text, "model": live.model}
            self._replies[key] = recorded
            self._save()
        text = recorded["text"]
        return LlmResponse(
            text=text,
            model=recorded["model"],
            data=parse_object(text) if response_schema is not None else None,
        )

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        content = json.dumps(self._replies, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
        temporary = self._path.with_suffix(".tmp")
        temporary.write_text(content, encoding="utf-8", newline="\n")
        temporary.replace(self._path)
