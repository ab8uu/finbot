"""What the matchers compare, how candidates are blocked, and how a pair is scored.

The left side of every pair is an *expected credit*: one month of net pay on
a confirmed salary certificate, owed by the employer the certificate names.
The right side is an imported record. A pair is only considered when the
record is a credit that falls inside the month's pay window - that window is
the blocking key of UC-08 step 5, and it keeps the comparison linear in the
number of records rather than quadratic.

Each matcher decides one thing: how sure it is that the record names the
same payer (its *identity* signal). The amount and the date are judged the
same way for every method, here, so the three scores differ only in how the
payer was recognised and stay comparable when the results are merged.

The payer is a gate, not one vote among three: the score is the identity
signal scaled by how well the amount and date agree, so a stranger paying
the certified amount on pay day still scores near zero, while the employer
paying the wrong amount still pairs - and is then flagged for the amount.
"""

from __future__ import annotations

import bisect
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from finbot.domain.enums import MatchMethod

# A month's salary is looked for from the 15th to the 14th of the next month.
PAY_WINDOW_START_DAY = 15
# Inside the window, a credit from the 25th to the 5th is on the usual pay day.
USUAL_PAY_FROM_DAY = 25
USUAL_PAY_UNTIL_DAY = 5
OFF_DAY_DATE_SCORE = 0.8
# An amount the certificate does not state is neither evidence for nor against.
UNKNOWN_AMOUNT_SCORE = 0.5
# score = identity x (AGREEMENT_FLOOR + (1 - AGREEMENT_FLOOR) x agreement), where
# agreement = AMOUNT_SHARE x amount closeness + DATE_SHARE x date closeness.
AGREEMENT_FLOOR = 0.6
AMOUNT_SHARE = 0.7
DATE_SHARE = 0.3
SCORE_DECIMALS = 4
METHOD_PRIORITY = {MatchMethod.EXACT: 0, MatchMethod.FUZZY: 1, MatchMethod.SEMANTIC: 2}
_DECEMBER = 12


@dataclass(frozen=True, slots=True)
class ExpectedCredit:
    """One month of certified net pay, which should appear as one credit."""

    ref: str
    document_id: UUID
    period: str
    employer: str
    expected_amount: Decimal | None

    @property
    def window(self) -> tuple[date, date]:
        """The pay window of this month."""
        return pay_window(self.period)


@dataclass(frozen=True, slots=True)
class CandidateRecord:
    """An imported record with its text decrypted, in memory only, for one run."""

    record_id: UUID
    import_id: UUID
    row_number: int
    record_date: date
    amount: Decimal
    description: str
    counterparty: str | None = None
    reference: str | None = None

    @property
    def sort_key(self) -> tuple[date, str, int]:
        """File order across imports, so ties always break the same way."""
        return (self.record_date, str(self.import_id), self.row_number)


@dataclass(frozen=True, slots=True)
class CandidatePair:
    """A record that could be this month's salary."""

    entry: ExpectedCredit
    record: CandidateRecord


@dataclass(frozen=True, slots=True)
class MethodScore:
    """One matcher's verdict on one pair, with its field-level reasons (FR-REC-05)."""

    entry_ref: str
    record_id: UUID
    method: MatchMethod
    score: float
    reasons: Mapping[str, Any]

    @property
    def pair_key(self) -> tuple[str, str]:
        """Identifies the pair independently of the method."""
        return (self.entry_ref, str(self.record_id))

    @property
    def rank(self) -> tuple[float, int]:
        """Higher score first; on a tie, the stricter method."""
        return (-self.score, METHOD_PRIORITY[self.method])


def entry_ref(document_id: UUID, period: str) -> str:
    """The stable reference of one expected credit, e.g. ``<document id>:2025-07``."""
    return f"{document_id}:{period}"


def pay_window(period: str) -> tuple[date, date]:
    """From the 15th of the month to the 14th of the next, both inclusive."""
    year, month = (int(part) for part in period.split("-"))
    start = date(year, month, PAY_WINDOW_START_DAY)
    next_year, next_month = (year + 1, 1) if month == _DECEMBER else (year, month + 1)
    end = date(next_year, next_month, PAY_WINDOW_START_DAY) - timedelta(days=1)
    return start, end


def candidate_pairs(
    entries: Sequence[ExpectedCredit], records: Sequence[CandidateRecord]
) -> tuple[CandidatePair, ...]:
    """Every (month, credit) pair inside the month's pay window, in a fixed order."""
    incoming = sorted((r for r in records if r.amount > 0), key=lambda r: r.sort_key)
    dates = [r.record_date for r in incoming]
    pairs: list[CandidatePair] = []
    for entry in sorted(entries, key=lambda e: e.ref):
        start, end = entry.window
        low, high = bisect.bisect_left(dates, start), bisect.bisect_right(dates, end)
        pairs.extend(CandidatePair(entry, record) for record in incoming[low:high])
    return tuple(pairs)


def amount_closeness(expected: Decimal | None, actual: Decimal, tolerance: float) -> float:
    """1 for the certified amount, falling to 0 at ``tolerance`` relative difference."""
    if expected is None or expected <= 0:
        return UNKNOWN_AMOUNT_SCORE
    relative = float(abs(actual - expected) / expected)
    return max(0.0, 1.0 - relative / tolerance)


def date_closeness(period: str, record_date: date) -> float:
    """1 on the usual pay days at the month's end, a little less elsewhere in the window."""
    year, month = (int(part) for part in period.split("-"))
    in_month = (record_date.year, record_date.month) == (year, month)
    usual = (
        record_date.day >= USUAL_PAY_FROM_DAY
        if in_month
        else (record_date.day <= USUAL_PAY_UNTIL_DAY)
    )
    return 1.0 if usual else OFF_DAY_DATE_SCORE


def pair_score(identity: float, amount: float, on_date: float) -> float:
    """The score every method reports, rounded so equal inputs compare equal."""
    agreement = AMOUNT_SHARE * amount + DATE_SHARE * on_date
    scaled = identity * (AGREEMENT_FLOOR + (1.0 - AGREEMENT_FLOOR) * agreement)
    return round(min(1.0, max(0.0, scaled)), SCORE_DECIMALS)


def scored(
    pair: CandidatePair, method: MatchMethod, identity: float, tolerance: float
) -> MethodScore:
    """A matcher's identity signal combined with the shared amount and date judgement."""
    record, entry = pair.record, pair.entry
    amount = amount_closeness(entry.expected_amount, record.amount, tolerance)
    on_date = date_closeness(entry.period, record.record_date)
    difference = (
        str(record.amount - entry.expected_amount) if entry.expected_amount is not None else None
    )
    return MethodScore(
        entry_ref=entry.ref,
        record_id=record.record_id,
        method=method,
        score=pair_score(identity, amount, on_date),
        reasons={
            "identity": round(identity, SCORE_DECIMALS),
            "amount_closeness": round(amount, SCORE_DECIMALS),
            "amount_difference": difference,
            "date_closeness": on_date,
        },
    )
