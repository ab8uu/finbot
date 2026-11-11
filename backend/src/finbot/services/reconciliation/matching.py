"""What the matchers compare, how candidates are blocked, and how a pair is scored.

The left side of every pair is an *expected entry*: money a confirmed
document says moved, between the user and a named party, in a window of
dates (FR-REC-01). A salary certificate expects one credit of net pay a
month from the employer; a withholding certificate one payment after tax
from the withholding agent; an invoice one payment of its total, to or from
the seller. The right side is an imported record. A pair is only considered
when the record moves money the expected way inside the entry's window -
that window is the blocking key of UC-08 step 5, and it keeps the
comparison linear in the number of records rather than quadratic.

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
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from finbot.domain.enums import DocumentType, MatchMethod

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


CREDIT, DEBIT, EITHER = 1, -1, 0


@dataclass(frozen=True, slots=True)
class ExpectedEntry:
    """Money a confirmed document says moved, which should appear as one record.

    ``period`` labels the entry: a month (``2025-07``) on a salary certificate,
    ``payment <date>`` on a withholding certificate, ``invoice <number>`` on an
    invoice. ``party`` is who pays or is paid. Amounts compare by size; the
    ``direction`` says which way the money must move. ``alternates`` are
    amounts the document also states that a record may wrongly show instead -
    the gross before tax, an invoice's value before sales tax - which pair the
    record and are then reported as a tax-field mismatch.
    """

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
        """The dates a record must fall in: a salary month's pay window by default."""
        return self.dates if self.dates is not None else pay_window(self.period)

    def moves_money_the_expected_way(self, amount: Decimal) -> bool:
        """A credit for a credit, a debit for a debit, either for an invoice."""
        return amount != 0 and (self.direction == EITHER or (amount > 0) == (self.direction > 0))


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

    entry: ExpectedEntry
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
    entries: Sequence[ExpectedEntry], records: Sequence[CandidateRecord]
) -> tuple[CandidatePair, ...]:
    """Every (entry, record) pair inside the entry's window, in a fixed order."""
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
    """1 for the certified amount, falling to 0 at ``tolerance`` relative difference."""
    if expected is None or expected <= 0:
        return UNKNOWN_AMOUNT_SCORE
    relative = float(abs(abs(actual) - expected) / expected)
    return max(0.0, 1.0 - relative / tolerance)


def entry_amount_closeness(entry: ExpectedEntry, actual: Decimal, tolerance: float) -> float:
    """Closeness to the expected amount, or to an amount the document also states."""
    return max(
        amount_closeness(amount, actual, tolerance)
        for amount in (entry.expected_amount, *entry.alternates.values())
    )


def date_closeness(entry: ExpectedEntry, record_date: date) -> float:
    """1 on the usual days (a salary month's end), a little less elsewhere in the window."""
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
    """The score every method reports, rounded so equal inputs compare equal."""
    agreement = AMOUNT_SHARE * amount + DATE_SHARE * on_date
    scaled = identity * (AGREEMENT_FLOOR + (1.0 - AGREEMENT_FLOOR) * agreement)
    return round(min(1.0, max(0.0, scaled)), SCORE_DECIMALS)


def scored(
    pair: CandidatePair, method: MatchMethod, identity: float, tolerance: float
) -> MethodScore:
    """A matcher's identity signal combined with the shared amount and date judgement."""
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
