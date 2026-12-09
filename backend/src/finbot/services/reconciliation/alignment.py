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
    records: tuple[CandidateRecord, ...]
    aligned_count: int


def align_sources(records: Sequence[CandidateRecord]) -> AlignedRecords:
    by_import: dict[UUID, Counter[Key]] = {}
    for record in records:
        by_import.setdefault(record.import_id, Counter())[_key(record)] += 1
    if len(by_import) < 2:  # noqa: PLR2004 - one source has nothing to align with
        return AlignedRecords(tuple(records), 0)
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
