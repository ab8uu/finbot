"""A financial document and its lifecycle (SRS Figure 4.20).

Every state change goes through ``FinancialDocument.moved_to``, which accepts
only the transitions the state machine draws. A document cannot, for
example, jump from Uploaded straight to Extracted, or leave Discarded.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from finbot.domain.enums import DocumentStatus, DocumentType, RejectionReason
from finbot.domain.exceptions import InvalidDocumentStateError

_S = DocumentStatus

# Discarded is reachable from every state in which the owner can see the document.
_TRANSITIONS: dict[DocumentStatus, frozenset[DocumentStatus]] = {
    _S.UPLOADED: frozenset({_S.MASKED, _S.REJECTED, _S.DISCARDED}),
    _S.MASKED: frozenset({_S.EXTRACTING, _S.REJECTED, _S.DISCARDED}),
    _S.EXTRACTING: frozenset({_S.EXTRACTED, _S.NEEDS_REVIEW, _S.DISCARDED}),
    _S.NEEDS_REVIEW: frozenset({_S.EXTRACTED, _S.DISCARDED}),
    _S.EXTRACTED: frozenset({_S.DISCARDED}),
    _S.REJECTED: frozenset({_S.DISCARDED}),
    _S.DISCARDED: frozenset(),
}

# UC-04 precondition 3.
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
# The encrypted parts kept for a document, under its ``storage_ref``.
ORIGINAL_PART = "original"
MASKED_TEXT_PART = "masked-text"
DOCUMENT_PARTS = (ORIGINAL_PART, MASKED_TEXT_PART)

# States in which the pipeline is still working; the owner waits and polls.
PROCESSING_STATES = frozenset({_S.UPLOADED, _S.MASKED, _S.EXTRACTING})
# States in which the owner may review and correct fields (UC-06 precondition 1).
REVIEWABLE_STATES = frozenset({_S.NEEDS_REVIEW, _S.EXTRACTED})


def storage_ref_for(document_id: UUID) -> str:
    """Where a document's encrypted parts are kept in the blob store."""
    return f"documents/{document_id}"


def part_ref(storage_ref: str, part: str) -> str:
    """The blob reference of one part, e.g. ``documents/<id>/original``."""
    return f"{storage_ref}/{part}"


def part_context(document_id: UUID, part: str) -> bytes:
    """Encryption context binding a part's ciphertext to its document and role."""
    return f"{document_id}:{part}".encode()


def can_move(source: DocumentStatus, target: DocumentStatus) -> bool:
    """Whether Figure 4.20 draws a transition from ``source`` to ``target``."""
    return target in _TRANSITIONS[source]


@dataclass(frozen=True, slots=True)
class FinancialDocument:
    """An uploaded document. The file itself lives encrypted in the blob store.

    ``storage_ref`` and ``wrapped_data_key`` are cleared on discard: without the
    key the encrypted bytes are unrecoverable, which is what "destroyed" means
    here (UC-04 A3.11), while the row and its audit trail are kept.
    """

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

    @property
    def is_processing(self) -> bool:
        """The pipeline still owns this document."""
        return self.status in PROCESSING_STATES

    @property
    def is_reviewable(self) -> bool:
        """Its fields may be reviewed and corrected (UC-06)."""
        return self.status in REVIEWABLE_STATES

    def moved_to(self, status: DocumentStatus) -> FinancialDocument:
        """The same document in ``status``; raises if Figure 4.20 has no such arrow."""
        if not can_move(self.status, status):
            raise InvalidDocumentStateError(f"cannot move from {self.status} to {status}")
        return replace(self, status=status)

    def rejected(self, reason: RejectionReason) -> FinancialDocument:
        """Rejected with the reason the owner will be shown."""
        return replace(self.moved_to(DocumentStatus.REJECTED), rejection_reason=reason)

    def scored(self, confidence_score: float, page_count: int) -> FinancialDocument:
        """Record the overall confidence (the weakest field) and the page count."""
        return replace(self, confidence_score=confidence_score, page_count=page_count)

    def discarded(self, now: datetime) -> FinancialDocument:
        """Discarded: the key and blob reference go, the row stays (soft delete)."""
        return replace(
            self.moved_to(DocumentStatus.DISCARDED),
            discarded_at=now,
            storage_ref=None,
            wrapped_data_key=None,
        )
