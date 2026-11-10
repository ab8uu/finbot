"""The checks on a draft that need no model: each failure is a stable reason code.

* ``question_not_answered`` - the model itself says the evidence answers at
  most a related question, not the one asked;
* ``no_claims`` - the draft makes no checkable statement (often "the evidence
  does not say"), so there is nothing to verify and nothing to answer with;
* ``claim_without_evidence`` - a claim cites nothing;
* ``unknown_evidence`` - a claim cites a reference that was never given;
* ``figure_not_in_evidence`` - the draft states an amount, rate or date found
  neither in the evidence nor in the rule's working (R2);
* ``missing_verification_question`` - a claim cannot be checked.
"""

from __future__ import annotations

from collections.abc import Sequence

from finbot.domain.models.explanation import Draft, evidence_ref
from finbot.domain.models.knowledge_base import RetrievedEvidence
from finbot.services.verification.figures import figures, known_figures

NO_CLAIMS = "no_claims"
QUESTION_NOT_ANSWERED = "question_not_answered"
CLAIM_WITHOUT_EVIDENCE = "claim_without_evidence"
UNKNOWN_EVIDENCE = "unknown_evidence"
FIGURE_NOT_IN_EVIDENCE = "figure_not_in_evidence"
MISSING_VERIFICATION_QUESTION = "missing_verification_question"


def evidence_figures(evidence: Sequence[RetrievedEvidence], *also: str) -> set[str]:
    """Every figure the evidence (citation, dates, text) or the extra texts state."""
    texts = [
        f"{e.provision.source_title} {e.provision.section_ref} {e.provision.effective_from}"
        f" {e.provision.effective_to or ''} {e.provision.text}"
        for e in evidence
    ]
    return known_figures(*texts, *also)


def check_draft(
    draft: Draft, evidence: Sequence[RetrievedEvidence], *, allowed_texts: Sequence[str] = ()
) -> tuple[list[str], list[str]]:
    """Failure codes, and the figures the draft states that nothing supports."""
    if not draft.answers_question:
        return [QUESTION_NOT_ANSWERED], []
    if not draft.claims:
        return [NO_CLAIMS], []
    failures: list[str] = []
    known_refs = {evidence_ref(i) for i in range(len(evidence))}
    cited = [ref for claim in draft.claims for ref in claim.evidence_refs]
    if any(not claim.evidence_refs for claim in draft.claims):
        failures.append(CLAIM_WITHOUT_EVIDENCE)
    if any(ref not in known_refs for ref in cited):
        failures.append(UNKNOWN_EVIDENCE)
    if any(not claim.verification_question for claim in draft.claims):
        failures.append(MISSING_VERIFICATION_QUESTION)
    stated = figures(" ".join([draft.answer, *(claim.text for claim in draft.claims)]))
    stray = sorted(stated - evidence_figures(evidence, *allowed_texts))
    if stray:
        failures.append(FIGURE_NOT_IN_EVIDENCE)
    return failures, stray
