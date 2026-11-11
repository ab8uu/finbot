"""UC-08 steps 5-6: pay windows as blocking keys, and the shared amount and date scores."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from finbot.domain.enums import MatchMethod
from finbot.services.reconciliation.matching import (
    OFF_DAY_DATE_SCORE,
    UNKNOWN_AMOUNT_SCORE,
    amount_closeness,
    candidate_pairs,
    date_closeness,
    pair_score,
    pay_window,
    scored,
)
from tests.unit.services.reconciliation.builders import NET, entry, pair, record


def test_a_pay_window_runs_from_the_fifteenth_to_the_fourteenth() -> None:
    assert pay_window("2025-07") == (date(2025, 7, 15), date(2025, 8, 14))


def test_december_s_window_ends_in_january() -> None:
    assert pay_window("2025-12") == (date(2025, 12, 15), date(2026, 1, 14))


def test_only_credits_inside_the_window_are_candidates() -> None:
    inside = record(on=date(2025, 8, 14))
    records = [
        inside,
        record(on=date(2025, 8, 15)),
        record(on=date(2025, 7, 14)),
        record(on=date(2025, 7, 28), amount=Decimal("-261166.00")),
    ]

    pairs = candidate_pairs([entry("2025-07")], records)

    assert [p.record.record_id for p in pairs] == [inside.record_id]


def test_candidates_come_out_in_the_same_order_whatever_the_input_order() -> None:
    records = [record(on=date(2025, 7, day)) for day in (28, 16, 20)]
    entries = [entry("2025-07"), entry("2025-08")]

    forward = candidate_pairs(entries, records)
    backward = candidate_pairs(entries[::-1], records[::-1])

    assert forward == backward


def test_the_certified_amount_is_fully_close() -> None:
    assert amount_closeness(NET, NET, 0.1) == 1.0


def test_closeness_falls_to_zero_at_the_tolerance() -> None:
    assert amount_closeness(Decimal(100), Decimal(90), 0.1) == 0.0


def test_closeness_is_proportional_inside_the_tolerance() -> None:
    assert amount_closeness(Decimal(100), Decimal(95), 0.1) == pytest.approx(0.5)


def test_an_unknown_amount_is_neutral() -> None:
    assert amount_closeness(None, NET, 0.1) == UNKNOWN_AMOUNT_SCORE


@pytest.mark.parametrize(
    ("on", "expected"),
    [
        (date(2025, 7, 25), 1.0),
        (date(2025, 8, 5), 1.0),
        (date(2025, 7, 20), OFF_DAY_DATE_SCORE),
        (date(2025, 8, 10), OFF_DAY_DATE_SCORE),
    ],
)
def test_the_usual_pay_days_score_highest(on: date, expected: float) -> None:
    assert date_closeness(entry(period="2025-07"), on) == expected


def test_a_perfect_pair_scores_one() -> None:
    assert pair_score(1.0, 1.0, 1.0) == 1.0


def test_a_stranger_paying_the_certified_amount_on_pay_day_scores_nothing() -> None:
    assert pair_score(0.0, 1.0, 1.0) == 0.0


def test_the_employer_paying_far_too_little_still_pairs() -> None:
    assert pair_score(1.0, 0.0, 1.0) == pytest.approx(0.72)


def test_scores_are_rounded_so_equal_inputs_compare_equal() -> None:
    assert pair_score(0.1 + 0.2, 0.3, 0.3) == pair_score(0.3, 0.3, 0.3)


def test_the_reasons_say_how_far_the_amount_is_off() -> None:
    short = pair(right=record(amount=NET - Decimal(10000)))

    reasons = scored(short, MatchMethod.FUZZY, identity=1.0, tolerance=0.1).reasons

    assert reasons["amount_difference"] == "-10000.00"
