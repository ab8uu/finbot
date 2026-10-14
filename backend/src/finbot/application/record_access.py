"""Shared checks and reads for the M3 application services.

Consent is checked the same way before any new processing, and a record is
opened (its text decrypted) the same way for its owner's view and for a
re-check. A record whose import key is gone - consent was withdrawn - is
simply absent: its content is unrecoverable by design.
"""

from __future__ import annotations

from collections.abc import Iterable
from uuid import UUID

from finbot.domain.exceptions import ConsentRequiredError
from finbot.interfaces.document_cipher import IDocumentCipher
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork
from finbot.services.reconciliation.matching import CandidateRecord
from finbot.services.reconciliation.record_crypto import RecordSealer


async def require_consent(unit: IUnitOfWork, user_id: UUID) -> None:
    """UC-04/UC-07 precondition: processing consent is on record."""
    user = await unit.users.get(user_id)
    if user is None or not user.has_consent:
        raise ConsentRequiredError("processing consent is not on record")


async def open_records(
    unit: IUnitOfWork, cipher: IDocumentCipher, user_id: UUID, record_ids: Iterable[UUID]
) -> dict[UUID, CandidateRecord]:
    """The user's records that still exist, readable; missing ones are left out."""
    sealers: dict[UUID, RecordSealer | None] = {}
    opened: dict[UUID, CandidateRecord] = {}
    for record_id in record_ids:
        record = await unit.transactions.get_record(record_id)
        if record is None or record.user_id != user_id:
            continue
        if record.import_id not in sealers:
            found = await unit.transactions.get_import(record.import_id)
            key = found.wrapped_data_key if found is not None else None
            sealers[record.import_id] = (
                RecordSealer(cipher, cipher.unwrap(key)) if key is not None else None
            )
        sealer = sealers[record.import_id]
        if sealer is not None:
            opened[record_id] = sealer.open(record)
    return opened
