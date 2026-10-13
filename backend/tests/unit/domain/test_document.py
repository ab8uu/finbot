"""SRS Figure 4.20: the document lifecycle accepts only the transitions it draws."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from finbot.domain.enums import DocumentStatus, DocumentType, RejectionReason
from finbot.domain.exceptions import InvalidDocumentStateError
from finbot.domain.models.document import FinancialDocument, can_move

NOW = datetime(2026, 10, 13, 9, 0, tzinfo=UTC)
S = DocumentStatus

DRAWN = {
    (S.UPLOADED, S.MASKED),
    (S.UPLOADED, S.REJECTED),
    (S.MASKED, S.EXTRACTING),
    (S.MASKED, S.REJECTED),
    (S.EXTRACTING, S.EXTRACTED),
    (S.EXTRACTING, S.NEEDS_REVIEW),
    (S.NEEDS_REVIEW, S.EXTRACTED),
    *((state, S.DISCARDED) for state in S if state is not S.DISCARDED),
}


def _document(status: DocumentStatus = S.UPLOADED) -> FinancialDocument:
    return FinancialDocument(
        document_id=uuid4(),
        user_id=uuid4(),
        document_type=DocumentType.SALARY_CERTIFICATE,
        tax_year=2026,
        mime_type="application/pdf",
        status=status,
        uploaded_at=NOW,
        storage_ref="documents/abc",
        wrapped_data_key=b"wrapped",
    )


@pytest.mark.parametrize("source", list(S))
@pytest.mark.parametrize("target", list(S))
def test_only_drawn_transitions_are_allowed(source: S, target: S) -> None:
    assert can_move(source, target) is ((source, target) in DRAWN)


def test_an_undrawn_transition_is_refused() -> None:
    with pytest.raises(InvalidDocumentStateError):
        _document(S.UPLOADED).moved_to(S.EXTRACTED)


def test_nothing_leaves_discarded() -> None:
    discarded = _document().discarded(NOW)

    with pytest.raises(InvalidDocumentStateError):
        discarded.moved_to(S.UPLOADED)


def test_discarding_destroys_the_key_and_blob_reference_but_keeps_the_record() -> None:
    discarded = _document(S.NEEDS_REVIEW).discarded(NOW)

    assert (discarded.status, discarded.discarded_at) == (S.DISCARDED, NOW)
    assert (discarded.storage_ref, discarded.wrapped_data_key) == (None, None)


def test_rejection_records_its_reason() -> None:
    rejected = _document().rejected(RejectionReason.IMAGE_QUALITY_TOO_LOW)

    assert (rejected.status, rejected.rejection_reason) == (
        S.REJECTED,
        RejectionReason.IMAGE_QUALITY_TOO_LOW,
    )


@pytest.mark.parametrize(
    ("status", "processing", "reviewable"),
    [
        (S.UPLOADED, True, False),
        (S.MASKED, True, False),
        (S.EXTRACTING, True, False),
        (S.NEEDS_REVIEW, False, True),
        (S.EXTRACTED, False, True),
        (S.REJECTED, False, False),
        (S.DISCARDED, False, False),
    ],
)
def test_processing_and_review_states(status: S, processing: bool, reviewable: bool) -> None:
    document = _document(status)

    assert (document.is_processing, document.is_reviewable) == (processing, reviewable)


def test_scoring_records_confidence_and_pages() -> None:
    scored = _document(S.EXTRACTING).scored(0.42, page_count=2)

    assert (scored.confidence_score, scored.page_count) == (0.42, 2)
