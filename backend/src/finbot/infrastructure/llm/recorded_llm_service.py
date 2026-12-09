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
    REPLAY = "replay"
    RECORD = "record"


def recording_key(prompt: str, response_schema: Mapping[str, Any] | None) -> str:
    canonical = json.dumps({"prompt": prompt, "schema": response_schema}, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class RecordedLlmService:
    def __init__(
        self,
        path: Path,
        *,
        mode: RecordingMode = RecordingMode.REPLAY,
        delegate: ILlmService | None = None,
    ) -> None:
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
