from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import structlog

from finbot.domain.enums import SupportStatus
from finbot.domain.models.explanation import (
    CONFIDENT_THRESHOLD,
    ClaimCheck,
    Draft,
    VerificationOutcome,
    evidence_listing,
    evidence_ref,
)
from finbot.domain.models.knowledge_base import RetrievedEvidence
from finbot.interfaces.llm_service import ILlmService, LlmUnavailableError
from finbot.services.verification.claim_checker import check_draft

MAX_TOKENS = 4096
NOT_VERIFIED = "claims_not_verified"
VERIFIER_UNAVAILABLE = "verifier_unavailable"
LOW_CONFIDENCE = "low_confidence"
DEGRADED_CONFIDENCE = 0.85
_UNANSWERED = "The evidence does not say."

ANSWERS_SCHEMA: Mapping[str, Any] = {
    "type": "object",
    "properties": {
        "answers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "index": {"type": "integer"},
                    "answer": {"type": "string"},
                    "evidence_ids": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["index", "answer", "evidence_ids"],
            },
        }
    },
    "required": ["answers"],
}
CHECK_SCHEMA: Mapping[str, Any] = {
    "type": "object",
    "properties": {
        "verdicts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "index": {"type": "integer"},
                    "consistent": {"type": "boolean"},
                    "reason": {"type": "string"},
                },
                "required": ["index", "consistent", "reason"],
            },
        }
    },
    "required": ["verdicts"],
}

_logger = structlog.get_logger(__name__)


class VerificationService:
    def __init__(self, llm: ILlmService) -> None:
        self._llm = llm

    async def verify(
        self,
        draft: Draft,
        evidence: Sequence[RetrievedEvidence],
        *,
        working: Sequence[str] = (),
        stated_by_user: Sequence[str] = (),
        degraded: bool = False,
        allow_partial: bool = False,
    ) -> VerificationOutcome:
        failures, stray = check_draft(draft, evidence, allowed_texts=[*working, *stated_by_user])
        if failures:
            _logger.info("draft_failed_checks", failures=failures, stray_figures=len(stray))
            return _escalated(failures)
        try:
            answers = await self._answer(draft, evidence, working)
            checks = await self._cross_check(draft, answers, evidence, working)
        except LlmUnavailableError:
            return _escalated([VERIFIER_UNAVAILABLE])
        consistent = sum(check.consistent for check in checks)
        confidence = consistent / len(draft.claims) * (DEGRADED_CONFIDENCE if degraded else 1.0)
        failures = []
        if consistent < len(draft.claims):
            failures.append(NOT_VERIFIED)
        if confidence < CONFIDENT_THRESHOLD:
            failures.append(LOW_CONFIDENCE)
        if failures and allow_partial and consistent > 0:
            return _partial(draft, checks, evidence, confidence)
        cited = {ref for claim in draft.claims for ref in claim.evidence_refs}
        cited_in_order = tuple(
            evidence_ref(i) for i in range(len(evidence)) if evidence_ref(i) in cited
        )
        return VerificationOutcome(
            support_status=SupportStatus.ESCALATED if failures else SupportStatus.SUPPORTED,
            confidence=round(confidence, 3),
            checks=checks,
            failures=tuple(failures),
            cited_refs=() if failures else cited_in_order,
        )

    async def _answer(
        self, draft: Draft, evidence: Sequence[RetrievedEvidence], working: Sequence[str]
    ) -> list[str]:
        questions = "\n".join(
            f"{i}. {claim.verification_question}" for i, claim in enumerate(draft.claims)
        )
        calculation = (
            ["", "Calculation by FinBot's tested rule:", *(f"- {line}" for line in working)]
            if working
            else []
        )
        source = "the evidence and the calculation" if working else "the evidence"
        prompt = "\n".join(
            [
                f"Answer each question completely, using ONLY {source} below, in English and in"
                " the evidence's own words: include every condition and detail the evidence"
                " gives. Quote the figures exactly as written. If"
                f' {source} does not answer a question, say "{_UNANSWERED}"'
                " Cite the evidence ids you used.",
                "",
                "Evidence:",
                evidence_listing(evidence),
                *calculation,
                "",
                "Questions:",
                questions,
            ]
        )
        response = await self._llm.complete(
            prompt, max_tokens=MAX_TOKENS, temperature=0.0, response_schema=ANSWERS_SCHEMA
        )
        by_index = _by_index(response.data, "answers", "answer")
        return [str(by_index.get(i, _UNANSWERED)) for i in range(len(draft.claims))]

    async def _cross_check(
        self,
        draft: Draft,
        answers: list[str],
        evidence: Sequence[RetrievedEvidence],
        working: Sequence[str],
    ) -> tuple[ClaimCheck, ...]:
        pairs = "\n".join(
            f"{i}. Claim: {claim.text}\n   Verified answer: {answer}"
            for i, (claim, answer) in enumerate(zip(draft.claims, answers, strict=True))
        )
        calculation = (
            ["", "Calculation by FinBot's tested rule:", *(f"- {line}" for line in working)]
            if working
            else []
        )
        prompt = "\n".join(
            [
                "For each claim, decide whether the law below supports every part of it. Each"
                " claim comes with a verified answer, read from the same law by someone who"
                " never saw the claim. A claim is consistent only if the evidence (or the"
                " calculation) states everything the claim says. It is not consistent if"
                " anything it says contradicts the evidence or is not stated in it, if it"
                " leaves out a condition without which it would be wrong, or if the verified"
                " answer says the evidence does not say. Leaving out other details is fine."
                " The claims are parts of one answer, read together: a condition or exception"
                " that another claim states is not missing from this one."
                " Claims may be in Urdu or Roman Urdu; judge their meaning.",
                "",
                "Evidence:",
                evidence_listing(evidence),
                *calculation,
                "",
                "Claims:",
                pairs,
            ]
        )
        response = await self._llm.complete(
            prompt, max_tokens=MAX_TOKENS, temperature=0.0, response_schema=CHECK_SCHEMA
        )
        verdicts = _by_index(response.data, "verdicts", None)
        checks = []
        for i, answer in enumerate(answers):
            verdict = verdicts.get(i)
            consistent = isinstance(verdict, Mapping) and verdict.get("consistent") is True
            reason = (
                str(verdict.get("reason", "")) if isinstance(verdict, Mapping) else "no verdict"
            )
            checks.append(ClaimCheck(i, answer, consistent, reason))
        return tuple(checks)


def _by_index(data: Mapping[str, Any] | None, key: str, field: str | None) -> dict[int, Any]:
    found: dict[int, Any] = {}
    for item in (data or {}).get(key, []) or []:
        if isinstance(item, Mapping) and isinstance(item.get("index"), int):
            found.setdefault(item["index"], item.get(field) if field else item)
    return found


def _partial(
    draft: Draft,
    checks: Sequence[ClaimCheck],
    evidence: Sequence[RetrievedEvidence],
    confidence: float,
) -> VerificationOutcome:
    confirmed = {check.claim_index for check in checks if check.consistent}
    kept = [claim for index, claim in enumerate(draft.claims) if index in confirmed]
    cited = {ref for claim in kept for ref in claim.evidence_refs}
    _logger.info("draft_partly_confirmed", kept=len(kept), dropped=len(draft.claims) - len(kept))
    return VerificationOutcome(
        support_status=SupportStatus.SUPPORTED,
        confidence=round(confidence, 3),
        checks=tuple(checks),
        failures=(),
        cited_refs=tuple(evidence_ref(i) for i in range(len(evidence)) if evidence_ref(i) in cited),
        partial_answer="\n".join(f"- {claim.text}" for claim in kept),
    )


def _escalated(failures: list[str]) -> VerificationOutcome:
    return VerificationOutcome(
        support_status=SupportStatus.ESCALATED,
        confidence=0.0,
        checks=(),
        failures=tuple(failures),
        cited_refs=(),
    )
