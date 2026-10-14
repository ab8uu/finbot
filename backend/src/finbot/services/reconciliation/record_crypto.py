"""Sealing a record's free text under its import's data key, and opening it again.

A narration, counterparty or reference can name a person or an account, so
each is encrypted on its own, bound to the record and the field: a
ciphertext moved to another record or another field fails to decrypt. Dates,
amounts and categories stay plain because matching and reporting need them
and they identify no one. Opened text lives only in memory, for one run.
"""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID, uuid4

from finbot.domain.enums import RecordField
from finbot.domain.models.transaction import TransactionRecord, record_context
from finbot.interfaces.document_cipher import IDocumentCipher
from finbot.services.reconciliation.matching import CandidateRecord
from finbot.services.reconciliation.record_rows import ParsedRecord


class RecordSealer:
    """Encrypts and decrypts record text with one import's data key."""

    def __init__(self, cipher: IDocumentCipher, data_key: bytes) -> None:
        """``data_key`` is the import's unwrapped key, held only for this operation."""
        self._cipher = cipher
        self._key = data_key

    def seal(
        self,
        parsed: ParsedRecord,
        *,
        user_id: UUID,
        import_id: UUID,
        new_id: Callable[[], UUID] = uuid4,
    ) -> TransactionRecord:
        """A storable record whose text columns are ciphertext only."""
        record_id = new_id()
        return TransactionRecord(
            record_id=record_id,
            user_id=user_id,
            import_id=import_id,
            row_number=parsed.row_number,
            record_date=parsed.record_date,
            amount=parsed.amount,
            description=self._seal(record_id, RecordField.DESCRIPTION, parsed.description),
            category=parsed.category,
            counterparty=self._seal_optional(
                record_id, RecordField.COUNTERPARTY, parsed.counterparty
            ),
            reference=self._seal_optional(record_id, RecordField.REFERENCE, parsed.reference),
        )

    def open(self, record: TransactionRecord) -> CandidateRecord:
        """The record with its text readable, for matching or for its owner's view."""
        return CandidateRecord(
            record_id=record.record_id,
            import_id=record.import_id,
            row_number=record.row_number,
            record_date=record.record_date,
            amount=record.amount,
            description=self._open(record.record_id, RecordField.DESCRIPTION, record.description),
            counterparty=self._open_optional(
                record.record_id, RecordField.COUNTERPARTY, record.counterparty
            ),
            reference=self._open_optional(
                record.record_id, RecordField.REFERENCE, record.reference
            ),
        )

    def _seal(self, record_id: UUID, field: RecordField, text: str) -> bytes:
        return self._cipher.encrypt(
            self._key, text.encode("utf-8"), context=record_context(record_id, field)
        )

    def _seal_optional(self, record_id: UUID, field: RecordField, text: str | None) -> bytes | None:
        return self._seal(record_id, field, text) if text is not None else None

    def _open(self, record_id: UUID, field: RecordField, sealed: bytes) -> str:
        return self._cipher.decrypt(
            self._key, sealed, context=record_context(record_id, field)
        ).decode("utf-8")

    def _open_optional(
        self, record_id: UUID, field: RecordField, sealed: bytes | None
    ) -> str | None:
        return self._open(record_id, field, sealed) if sealed is not None else None
