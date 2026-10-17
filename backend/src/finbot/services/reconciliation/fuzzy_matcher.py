"""The fuzzy matcher: payer recognised by name similarity (RapidFuzz).

Catches the variations exact matching cannot: legal forms written
differently, abbreviations, an OCR'd letter, the name embedded in a longer
narration. The better of the counterparty and the narration is used.
"""

from __future__ import annotations

from collections.abc import Sequence

from finbot.domain.enums import MatchMethod
from finbot.services.reconciliation.matching import CandidatePair, MethodScore, scored
from finbot.services.reconciliation.names import name_similarity


def fuzzy_scores(pairs: Sequence[CandidatePair], tolerance: float) -> tuple[MethodScore, ...]:
    """A score for every pair."""
    return tuple(
        scored(pair, MatchMethod.FUZZY, identity=_identity(pair), tolerance=tolerance)
        for pair in pairs
    )


def _identity(pair: CandidatePair) -> float:
    employer, record = pair.entry.employer, pair.record
    similarity = name_similarity(employer, record.description)
    if record.counterparty:
        similarity = max(similarity, name_similarity(employer, record.counterparty))
    return similarity
