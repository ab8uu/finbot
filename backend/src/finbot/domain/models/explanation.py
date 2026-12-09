from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from finbot.domain.enums import SupportStatus
from finbot.domain.models.knowledge_base import RetrievedEvidence

CONFIDENT_THRESHOLD = 0.8


@dataclass(frozen=True, slots=True)
class Claim:
    text: str
    evidence_refs: tuple[str, ...]
    verification_question: str


@dataclass(frozen=True, slots=True)
class Draft:
    answer: str
    claims: tuple[Claim, ...]
    model: str
    answers_question: bool = True
    follow_up_questions: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ClaimCheck:
    claim_index: int
    verification_answer: str
    consistent: bool
    reason: str


@dataclass(frozen=True, slots=True)
class VerificationOutcome:
    support_status: SupportStatus
    confidence: float
    checks: tuple[ClaimCheck, ...]
    failures: tuple[str, ...]
    cited_refs: tuple[str, ...]
    partial_answer: str | None = None

    @property
    def supported(self) -> bool:
        return self.support_status is SupportStatus.SUPPORTED


def evidence_ref(index: int) -> str:
    return f"E{index + 1}"


def evidence_listing(evidence: Sequence[RetrievedEvidence]) -> str:
    blocks = []
    for index, item in enumerate(evidence):
        provision = item.provision
        ends = provision.effective_to.isoformat() if provision.effective_to else "still in force"
        header = (
            f"[{evidence_ref(index)}] {provision.source_title}, {provision.section_ref}"
            f" (in force {provision.effective_from.isoformat()} to {ends})"
        )
        note = f"\nNote: {provision.amendment_note}" if provision.amendment_note else ""
        blocks.append(f"{header}{note}\n{provision.text}")
    return "\n\n".join(blocks)
