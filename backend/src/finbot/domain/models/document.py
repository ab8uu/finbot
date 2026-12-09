from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from finbot.domain.enums import DocumentStatus, DocumentType, RejectionReason
from finbot.domain.exceptions import InvalidDocumentStateError

_S = DocumentStatus

_TRANSITIONS: dict[DocumentStatus, frozenset[DocumentStatus]] = {
    _S.UPLOADED: frozenset({_S.MASKED, _S.REJECTED, _S.DISCARDED}),
    _S.MASKED: frozenset({_S.EXTRACTING, _S.REJECTED, _S.DISCARDED}),
    _S.EXTRACTING: frozenset({_S.EXTRACTED, _S.NEEDS_REVIEW, _S.DISCARDED}),
    _S.NEEDS_REVIEW: frozenset({_S.EXTRACTED, _S.DISCARDED}),
    _S.EXTRACTED: frozenset({_S.DISCARDED}),
    _S.REJECTED: frozenset({_S.DISCARDED}),
    _S.DISCARDED: frozenset(),
}

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ORIGINAL_PART = "original"
MASKED_TEXT_PART = "masked-text"
DOCUMENT_PARTS = (ORIGINAL_PART, MASKED_TEXT_PART)

PROCESSING_STATES = frozenset({_S.UPLOADED, _S.MASKED, _S.EXTRACTING})
REVIEWABLE_STATES = frozenset({_S.NEEDS_REVIEW, _S.EXTRACTED})


def storage_ref_for(document_id: UUID) -> str:
    return f"documents/{document_id}"


def part_ref(storage_ref: str, part: str) -> str:
    return f"{storage_ref}/{part}"


def part_context(document_id: UUID, part: str) -> bytes:
    return f"{document_id}:{part}".encode()


def can_move(source: DocumentStatus, target: DocumentStatus) -> bool:
    return target in _TRANSITIONS[source]


@dataclass(frozen=True, slots=True)
class FinancialDocument:
    document_id: UUID
    user_id: UUID
    document_type: DocumentType
    tax_year: int
    mime_type: str
    status: DocumentStatus
    uploaded_at: datetime
    storage_ref: str | None
    wrapped_data_key: bytes | None
    page_count: int | None = None
    confidence_score: float | None = None
    rejection_reason: RejectionReason | None = None
    discarded_at: datetime | None = None
    detect_type: bool = False

    @property
    def is_processing(self) -> bool:
        return self.status in PROCESSING_STATES

    @property
    def is_reviewable(self) -> bool:
        return self.status in REVIEWABLE_STATES

    def moved_to(self, status: DocumentStatus) -> FinancialDocument:
        if not can_move(self.status, status):
            raise InvalidDocumentStateError(f"cannot move from {self.status} to {status}")
        return replace(self, status=status)

    def rejected(self, reason: RejectionReason) -> FinancialDocument:
        return replace(self.moved_to(DocumentStatus.REJECTED), rejection_reason=reason)

    def scored(self, confidence_score: float, page_count: int) -> FinancialDocument:
        return replace(self, confidence_score=confidence_score, page_count=page_count)

    def discarded(self, now: datetime) -> FinancialDocument:
        return replace(
            self.moved_to(DocumentStatus.DISCARDED),
            discarded_at=now,
            storage_ref=None,
            wrapped_data_key=None,
        )
