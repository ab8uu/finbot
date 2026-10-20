"""What the question and calculation graphs store besides the result itself.

The case summary is the escalation payload of brief section 1: what a
professional would need to pick the matter up (the masked question or the
calculation, the evidence found, the confidence, why it was not answered).
No case is created - UC-18 is out of scope. Verification notes keep the
verdict's reasons as stable codes and the verifier's per-claim findings.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any
from uuid import UUID

from finbot.domain.models.explanation import VerificationOutcome, evidence_ref
from finbot.domain.models.knowledge_base import RetrievedEvidence

# Why a question or calculation was not answered; stable codes the client shows.
NO_RELEVANT_EVIDENCE = "no_relevant_evidence"
CLAIMS_NOT_SUPPORTED = "claims_not_supported"


def evidence_summary(evidence: Sequence[RetrievedEvidence]) -> list[dict[str, str]]:
    """Each piece of evidence as a professional would look it up."""
    return [
        {
            "evidence_id": str(item.evidence_id),
            "source_title": item.provision.source_title,
            "section_ref": item.provision.section_ref,
            "provision_version": item.provision.version_id,
        }
        for item in evidence
    ]


def case_summary(
    reason: str,
    *,
    evidence: Sequence[RetrievedEvidence] = (),
    verification: VerificationOutcome | None = None,
    **facts: object,
) -> dict[str, Any]:
    """The escalation payload: the reason, the facts, the evidence and the verdict."""
    summary: dict[str, Any] = {"reason": reason, **facts, "evidence": evidence_summary(evidence)}
    if verification is not None:
        summary["confidence"] = verification.confidence
        summary["failures"] = list(verification.failures)
    return summary


def cited_evidence_ids(
    evidence: Sequence[RetrievedEvidence], refs: Sequence[str]
) -> tuple[UUID, ...]:
    """The stored ids of the evidence the references name, in the references' order."""
    by_ref = {evidence_ref(i): item.evidence_id for i, item in enumerate(evidence)}
    return tuple(by_ref[ref] for ref in refs if ref in by_ref)


def verification_notes(verification: VerificationOutcome, *, model: str) -> str:
    """The verdict's reasons, kept with it (FR-VER-04)."""
    return json.dumps(
        {
            "support_status": verification.support_status.value,
            "confidence": verification.confidence,
            "failures": list(verification.failures),
            "model": model,
            "checks": [
                {"claim": c.claim_index, "consistent": c.consistent, "reason": c.reason}
                for c in verification.checks
            ],
        },
        ensure_ascii=False,
    )
