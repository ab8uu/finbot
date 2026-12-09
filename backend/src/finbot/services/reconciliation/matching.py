from __future__ import annotations

import bisect
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from finbot.domain.enums import DocumentType, MatchMethod

PAY_WINDOW_START_DAY = 15
USUAL_PAY_FROM_DAY = 25
USUAL_PAY_UNTIL_DAY = 5
OFF_DAY_DATE_SCORE = 0.8
UNKNOWN_AMOUNT_SCORE = 0.5
AGREEMENT_FLOOR = 0.6
AMOUNT_SHARE = 0.7
DATE_SHARE = 0.3
SCORE_DECIMALS = 4
METHOD_PRIORITY = {MatchMethod.EXACT: 0, MatchMethod.FUZZY: 1, MatchMethod.SEMANTIC: 2}
_DECEMBER = 12


CREDIT, DEBIT, EITHER = 1, -1, 0


@dataclass(frozen=True, slots=True)
class ExpectedEntry:
    ref: str
    document_id: UUID
    period: str
    party: str
    expected_amount: Decimal | None
    kind: DocumentType = DocumentType.SALARY_CERTIFICATE
    direction: int = CREDIT
    dates: tuple[date, date] | None = None
    usual: tuple[date, date] | None = None
    alternates: Mapping[str, Decimal] = field(default_factory=dict)

    @property
    def window(self) -> tuple[date, date]:
        return self.dates if self.dates is not None else pay_window(self.period)

    def moves_money_the_expected_way(self, amount: Decimal) -> bool:
        return amount != 0 and (self.direction == EITHER or (amount > 0) == (self.direction > 0))


@dataclass(frozen=True, slots=True)
class CandidateRecord:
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
        return (self.record_date, str(self.import_id), self.row_number)


@dataclass(frozen=True, slots=True)
class CandidatePair:
    entry: ExpectedEntry
    record: CandidateRecord


@dataclass(frozen=True, slots=True)
class MethodScore:
    entry_ref: str
    record_id: UUID
    method: MatchMethod
    score: float
    reasons: Mapping[str, Any]

    @property
    def pair_key(self) -> tuple[str, str]:
        return (self.entry_ref, str(self.record_id))

    @property
    def rank(self) -> tuple[float, int]:
        return (-self.score, METHOD_PRIORITY[self.method])


def entry_ref(document_id: UUID, period: str) -> str:
    return f"{document_id}:{period}"


def pay_window(period: str) -> tuple[date, date]:
    year, month = (int(part) for part in period.split("-"))
    start = date(year, month, PAY_WINDOW_START_DAY)
    next_year, next_month = (year + 1, 1) if month == _DECEMBER else (year, month + 1)
    end = date(next_year, next_month, PAY_WINDOW_START_DAY) - timedelta(days=1)
    return start, end


def candidate_pairs(
    entries: Sequence[ExpectedEntry], records: Sequence[CandidateRecord]
) -> tuple[CandidatePair, ...]:
    ordered = sorted(records, key=lambda r: r.sort_key)
    dates = [r.record_date for r in ordered]
    pairs: list[CandidatePair] = []
    for entry in sorted(entries, key=lambda e: e.ref):
        start, end = entry.window
        low, high = bisect.bisect_left(dates, start), bisect.bisect_right(dates, end)
        pairs.extend(
            CandidatePair(entry, record)
            for record in ordered[low:high]
            if entry.moves_money_the_expected_way(record.amount)
        )
    return tuple(pairs)


def amount_closeness(expected: Decimal | None, actual: Decimal, tolerance: float) -> float:
    if expected is None or expected <= 0:
        return UNKNOWN_AMOUNT_SCORE
    relative = float(abs(abs(actual) - expected) / expected)
    return max(0.0, 1.0 - relative / tolerance)


def entry_amount_closeness(entry: ExpectedEntry, actual: Decimal, tolerance: float) -> float:
    return max(
        amount_closeness(amount, actual, tolerance)
        for amount in (entry.expected_amount, *entry.alternates.values())
    )


def date_closeness(entry: ExpectedEntry, record_date: date) -> float:
    if entry.usual is not None:
        return 1.0 if entry.usual[0] <= record_date <= entry.usual[1] else OFF_DAY_DATE_SCORE
    if entry.dates is not None:
        return 1.0
    year, month = (int(part) for part in entry.period.split("-"))
    in_month = (record_date.year, record_date.month) == (year, month)
    usual = (
        record_date.day >= USUAL_PAY_FROM_DAY
        if in_month
        else (record_date.day <= USUAL_PAY_UNTIL_DAY)
    )
    return 1.0 if usual else OFF_DAY_DATE_SCORE


def pair_score(identity: float, amount: float, on_date: float) -> float:
    agreement = AMOUNT_SHARE * amount + DATE_SHARE * on_date
    scaled = identity * (AGREEMENT_FLOOR + (1.0 - AGREEMENT_FLOOR) * agreement)
    return round(min(1.0, max(0.0, scaled)), SCORE_DECIMALS)


def scored(
    pair: CandidatePair, method: MatchMethod, identity: float, tolerance: float
) -> MethodScore:
    record, entry = pair.record, pair.entry
    amount = entry_amount_closeness(entry, record.amount, tolerance)
    on_date = date_closeness(entry, record.record_date)
    difference = (
        str(abs(record.amount) - entry.expected_amount)
        if entry.expected_amount is not None
        else None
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
