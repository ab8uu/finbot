from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID, uuid4

from finbot.domain.enums import MatchClass
from finbot.domain.models.reconciliation import MatchResult, Thresholds
from finbot.services.reconciliation.matching import (
    METHOD_PRIORITY,
    CandidatePair,
    CandidateRecord,
    ExpectedEntry,
    MethodScore,
)

PairKey = tuple[str, str]


@dataclass(frozen=True, slots=True)
class Assignment:
    entry: ExpectedEntry
    record: CandidateRecord
    best: MethodScore
    match_class: MatchClass


def merge(outputs: Iterable[Sequence[MethodScore]]) -> tuple[MethodScore, ...]:
    return tuple(
        sorted(
            (score for output in outputs for score in output),
            key=lambda s: (s.pair_key, METHOD_PRIORITY[s.method]),
        )
    )


def best_per_pair(scores: Sequence[MethodScore]) -> dict[PairKey, MethodScore]:
    best: dict[PairKey, MethodScore] = {}
    for score in scores:
        current = best.get(score.pair_key)
        if current is None or score.rank < current.rank:
            best[score.pair_key] = score
    return best


def assign(
    pairs: Sequence[CandidatePair], best: Mapping[PairKey, MethodScore], thresholds: Thresholds
) -> tuple[Assignment, ...]:
    ranked = sorted(
        (pair for pair in pairs if _key(pair) in best),
        key=lambda pair: (best[_key(pair)].rank, pair.entry.ref, pair.record.sort_key),
    )
    taken_entries: set[str] = set()
    taken_records: set[UUID] = set()
    assignments: list[Assignment] = []
    for pair in ranked:
        winner = best[_key(pair)]
        match_class = thresholds.classify(winner.score)
        if match_class is MatchClass.UNMATCHED:
            break
        if pair.entry.ref in taken_entries or pair.record.record_id in taken_records:
            continue
        taken_entries.add(pair.entry.ref)
        taken_records.add(pair.record.record_id)
        assignments.append(Assignment(pair.entry, pair.record, winner, match_class))
    return tuple(sorted(assignments, key=lambda a: a.entry.ref))


def match_results(
    run_id: UUID,
    scores: Sequence[MethodScore],
    assignments: Sequence[Assignment],
    thresholds: Thresholds,
    new_id: Callable[[], UUID] = uuid4,
) -> tuple[MatchResult, ...]:
    winners = {(a.best.pair_key, a.best.method) for a in assignments}
    return tuple(
        MatchResult(
            match_id=new_id(),
            run_id=run_id,
            left_ref=score.entry_ref,
            right_ref=str(score.record_id),
            method=score.method,
            match_class=thresholds.classify(score.score),
            score=score.score,
            reasons=score.reasons,
            selected=(score.pair_key, score.method) in winners,
        )
        for score in scores
    )


def _key(pair: CandidatePair) -> PairKey:
    return (pair.entry.ref, str(pair.record.record_id))
