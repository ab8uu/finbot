"""UC-08 step 7: merging the parallel matchers deterministically, and one-to-one pairing."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from itertools import permutations
from uuid import UUID

from finbot.domain.enums import MatchClass, MatchMethod
from finbot.domain.models.reconciliation import Thresholds
from finbot.services.reconciliation.exact_matcher import exact_scores
from finbot.services.reconciliation.fuzzy_matcher import fuzzy_scores
from finbot.services.reconciliation.matching import MethodScore, candidate_pairs
from finbot.services.reconciliation.scorer import assign, best_per_pair, match_results, merge
from tests.unit.services.reconciliation.builders import EMPLOYER, NET, entry, pair, record

RUN_ID = UUID("00000000-0000-4000-8000-0000000000aa")


def _score(method: MatchMethod, value: float, record_id: UUID) -> MethodScore:
    return MethodScore("doc:2025-07", record_id, method, value, {})


def test_the_merge_is_the_same_whatever_order_the_matchers_finish_in() -> None:
    records = [record(counterparty=EMPLOYER), record(), record(on=date(2025, 7, 20))]
    pairs = candidate_pairs([entry()], records)
    semantic = tuple(
        MethodScore(p.entry.ref, p.record.record_id, MatchMethod.SEMANTIC, 0.7, {}) for p in pairs
    )
    outputs = [exact_scores(pairs, 0.1), fuzzy_scores(pairs, 0.1), semantic]

    merged = [merge(order) for order in permutations(outputs)]

    assert all(result == merged[0] for result in merged)


def test_the_pairing_is_the_same_whatever_order_the_matchers_finish_in() -> None:
    records = [record(), record()]
    pairs = candidate_pairs([entry()], records)
    outputs = [exact_scores(pairs, 0.1), fuzzy_scores(pairs, 0.1)]

    chosen = {
        assign(pairs, best_per_pair(merge(order)), Thresholds())[0].record.record_id
        for order in permutations(outputs)
    }

    assert len(chosen) == 1


def test_the_stricter_method_wins_a_tie() -> None:
    record_id = record().record_id
    scores = merge(
        [[_score(MatchMethod.FUZZY, 1.0, record_id)], [_score(MatchMethod.EXACT, 1.0, record_id)]]
    )

    (best,) = best_per_pair(scores).values()

    assert best.method is MatchMethod.EXACT


def test_the_higher_score_wins_whatever_its_method() -> None:
    record_id = record().record_id
    scores = merge(
        [
            [_score(MatchMethod.FUZZY, 0.7, record_id)],
            [_score(MatchMethod.SEMANTIC, 0.9, record_id)],
        ]
    )

    (best,) = best_per_pair(scores).values()

    assert best.method is MatchMethod.SEMANTIC


def test_a_record_pays_at_most_one_month() -> None:
    late_july = record(on=date(2025, 8, 3))
    pairs = candidate_pairs([entry("2025-07"), entry("2025-08")], [late_july])
    best = best_per_pair(merge([fuzzy_scores(pairs, 0.1)]))

    assignments = assign(pairs, best, Thresholds())

    assert [a.entry.period for a in assignments] == ["2025-07"]


def test_a_month_takes_its_best_record() -> None:
    exact, short = record(), record(amount=NET - Decimal(5000))
    pairs = candidate_pairs([entry()], [short, exact])
    best = best_per_pair(merge([fuzzy_scores(pairs, 0.1)]))

    (assignment,) = assign(pairs, best, Thresholds())

    assert assignment.record.record_id == exact.record_id


def test_a_pair_below_the_probable_threshold_is_never_taken() -> None:
    stranger = pair(right=record(description="ATM CASH WITHDRAWAL", counterparty=None))
    best = best_per_pair(merge([fuzzy_scores([stranger], 0.1)]))

    assert assign([stranger], best, Thresholds()) == ()


def test_a_probable_pair_is_taken_and_classed_probable() -> None:
    far_short = pair(right=record(amount=NET * Decimal("0.5")))
    best = best_per_pair(merge([fuzzy_scores([far_short], 0.1)]))

    (assignment,) = assign([far_short], best, Thresholds())

    assert assignment.match_class is MatchClass.PROBABLE


def test_every_method_s_score_is_stored_with_its_class() -> None:
    candidate = pair(right=record(counterparty=EMPLOYER))
    scores = merge([exact_scores([candidate], 0.1), fuzzy_scores([candidate], 0.1)])

    assignments = assign([candidate], best_per_pair(scores), Thresholds())

    results = match_results(RUN_ID, scores, assignments, Thresholds())

    assert [(r.method, r.match_class, r.score, r.selected) for r in results] == [
        (MatchMethod.EXACT, MatchClass.MATCHED, 1.0, True),
        (MatchMethod.FUZZY, MatchClass.MATCHED, 1.0, False),
    ]
