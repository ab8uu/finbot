"""A drafted explanation and the Chain-of-Verification verdict on it (UC-10 steps 4-6, FR-VER).

A draft is split into short claims. Each claim names the evidence it rests
on (``E1``, ``E2``... - the order the evidence was given to the model) and
carries a question whose answer, read from the evidence alone, would confirm
or refute it. Verification answers those questions without seeing the
draft, then compares each answer with its claim.

The verdict is binary (R3). A draft that fails is never revised and retried:
that would be regeneration, which SRS 3.5 rules out.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from finbot.domain.enums import SupportStatus
from finbot.domain.models.knowledge_base import RetrievedEvidence

# FR-VER-03: below this confidence a result goes to human review, i.e. is escalated.
CONFIDENT_THRESHOLD = 0.8


@dataclass(frozen=True, slots=True)
class Claim:
    """One checkable statement of a draft."""

    text: str
    evidence_refs: tuple[str, ...]
    verification_question: str


@dataclass(frozen=True, slots=True)
class Draft:
    """What the language model proposed; nothing in it reaches a user unverified."""

    answer: str
    claims: tuple[Claim, ...]
    model: str
    # The model's own judgement that the evidence answers the question asked, not merely
    # a related one; when it does not, there is nothing to answer with.
    answers_question: bool = True


@dataclass(frozen=True, slots=True)
class ClaimCheck:
    """How one claim fared."""

    claim_index: int
    verification_answer: str
    consistent: bool
    reason: str


@dataclass(frozen=True, slots=True)
class VerificationOutcome:
    """The verdict, how sure it is, and why.

    ``cited_refs`` are the evidence references the verified claims rest on, in
    evidence order: those, and only those, are cited with an answer.
    ``failures`` are stable reason codes; empty when the draft is supported.
    ``partial_answer`` is set when only some claims were confirmed and a partial
    answer was allowed: the confirmed claims alone, to show in place of the draft.
    """

    support_status: SupportStatus
    confidence: float
    checks: tuple[ClaimCheck, ...]
    failures: tuple[str, ...]
    cited_refs: tuple[str, ...]
    partial_answer: str | None = None

    @property
    def supported(self) -> bool:
        """True when the draft may be shown."""
        return self.support_status is SupportStatus.SUPPORTED


def evidence_ref(index: int) -> str:
    """The reference a model uses for the evidence at ``index`` (0-based): E1, E2, ..."""
    return f"E{index + 1}"


def evidence_listing(evidence: Sequence[RetrievedEvidence]) -> str:
    """The evidence as every prompt shows it: reference, citation, dates, amendment, text."""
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
