"""A scripted ILlmService that records every prompt it is sent (the PII spy, brief section 9)."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from finbot.interfaces.llm_service import LlmResponse, LlmUnavailableError


def _kind(schema: Mapping[str, Any] | None) -> str:
    if schema is None:
        return "text"
    return next(iter(schema.get("properties", {})), "text")


class ScriptedLlm:
    """Replies are queued per schema: "answer" (drafts), "answers", "verdicts"."""

    def __init__(self, replies: Mapping[str, list[Mapping[str, Any]]] | None = None) -> None:
        self.replies = {kind: list(queue) for kind, queue in (replies or {}).items()}
        self.prompts: list[str] = []
        self.unavailable = False

    def queue(self, kind: str, *replies: Mapping[str, Any]) -> None:
        self.replies.setdefault(kind, []).extend(replies)

    async def complete(
        self,
        prompt: str,
        *,
        max_tokens: int,
        temperature: float,
        response_schema: Mapping[str, Any] | None = None,
    ) -> LlmResponse:
        self.prompts.append(prompt)
        if self.unavailable:
            raise LlmUnavailableError("simulated outage")
        queue = self.replies.get(_kind(response_schema), [])
        if not queue:
            raise LlmUnavailableError(f"no scripted reply for {_kind(response_schema)}")
        data = dict(queue.pop(0))
        return LlmResponse(text=json.dumps(data), model="scripted", data=data)


def draft_reply(answer: str, *claims: tuple[str, list[str], str]) -> dict[str, Any]:
    """A draft: answer text and (claim, evidence ids, verification question) triples."""
    return {
        "answer": answer,
        "answers_question": True,
        "claims": [
            {"claim": text, "evidence_ids": refs, "verification_question": question}
            for text, refs, question in claims
        ],
    }


def answers_reply(*answers: str) -> dict[str, Any]:
    return {
        "answers": [{"index": i, "answer": a, "evidence_ids": []} for i, a in enumerate(answers)]
    }


def verdicts_reply(*consistent: bool) -> dict[str, Any]:
    return {
        "verdicts": [{"index": i, "consistent": c, "reason": "r"} for i, c in enumerate(consistent)]
    }
