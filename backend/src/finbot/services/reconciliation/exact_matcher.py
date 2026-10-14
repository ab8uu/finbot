"""The exact matcher: same payer key, same amount, inside the pay window.

It recognises a payer only when the employer's name, folded for case and
punctuation and nothing else, is the record's counterparty or appears whole
in its narration. It is the strictest method and the cheapest, and it is the
baseline the other two must improve on (UC-08 Qualities).
"""

from __future__ import annotations

from collections.abc import Sequence

from finbot.domain.enums import MatchMethod
from finbot.services.reconciliation.matching import CandidatePair, MethodScore, scored
from finbot.services.reconciliation.names import contains_key, identity_key


def exact_scores(pairs: Sequence[CandidatePair], tolerance: float) -> tuple[MethodScore, ...]:
    """A score for each pair whose payer key and amount are identical; nothing for the rest."""
    found: list[MethodScore] = []
    for pair in pairs:
        key = identity_key(pair.entry.employer)
        record = pair.record
        same_payer = bool(key) and (
            (record.counterparty is not None and identity_key(record.counterparty) == key)
            or contains_key(record.description, key)
        )
        if same_payer and record.amount == pair.entry.expected_amount:
            found.append(scored(pair, MatchMethod.EXACT, identity=1.0, tolerance=tolerance))
    return tuple(found)
