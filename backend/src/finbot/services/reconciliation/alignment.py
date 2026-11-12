"""Aligning records from several sources before they are compared (FR-REC-01).

A user may import the same account twice over - the bank's CSV export and a
scanned statement of it, or a ledger that copies the bank lines. The same
transaction then arrives once from each source. Comparing both copies would
report a duplicate that is not one, or pair a document with one copy while
the other looks unexplained. So, before matching, a transaction found in
more than one import is kept from one of them only.

Two records are the same transaction when their date, amount and folded
narration agree; the reference is left out, because one source often lacks
it. Within a single import nothing is dropped: a repeat there is a real
duplicate (FR-REC-03) and is reported.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from finbot.services.reconciliation.matching import CandidateRecord
from finbot.services.reconciliation.names import identity_key

Key = tuple[object, ...]


@dataclass(frozen=True, slots=True)
class AlignedRecords:
    """The records to compare, and how many copies from other sources were set aside."""

    records: tuple[CandidateRecord, ...]
    aligned_count: int


def align_sources(records: Sequence[CandidateRecord]) -> AlignedRecords:
    """One copy of each transaction that more than one import holds."""
    by_import: dict[UUID, Counter[Key]] = {}
    for record in records:
        by_import.setdefault(record.import_id, Counter())[_key(record)] += 1
    if len(by_import) < 2:  # noqa: PLR2004 - one source has nothing to align with
        return AlignedRecords(tuple(records), 0)
    # For each transaction, the import that holds the most copies of it keeps them all;
    # the first import in file order wins a tie, so a run gives the same report twice.
    order = sorted(by_import, key=str)
    keeper: dict[Key, UUID] = {}
    for import_id in order:
        for key, count in by_import[import_id].items():
            if key not in keeper or count > by_import[keeper[key]][key]:
                keeper[key] = import_id
    kept = tuple(record for record in records if keeper[_key(record)] == record.import_id)
    return AlignedRecords(kept, len(records) - len(kept))


def _key(record: CandidateRecord) -> Key:
    return (record.record_date, record.amount, identity_key(record.description))
