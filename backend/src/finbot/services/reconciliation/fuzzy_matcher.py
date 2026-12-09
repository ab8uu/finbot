from __future__ import annotations

from collections.abc import Sequence

from finbot.domain.enums import MatchMethod
from finbot.services.reconciliation.matching import CandidatePair, MethodScore, scored
from finbot.services.reconciliation.names import name_similarity


def fuzzy_scores(pairs: Sequence[CandidatePair], tolerance: float) -> tuple[MethodScore, ...]:
    return tuple(
        scored(pair, MatchMethod.FUZZY, identity=_identity(pair), tolerance=tolerance)
        for pair in pairs
    )


def _identity(pair: CandidatePair) -> float:
    employer, record = pair.entry.party, pair.record
    similarity = name_similarity(employer, record.description)
    if record.counterparty:
        similarity = max(similarity, name_similarity(employer, record.counterparty))
    return similarity
