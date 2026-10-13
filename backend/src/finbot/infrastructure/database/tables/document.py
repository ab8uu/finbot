"""``financial_documents`` and ``extracted_fields`` (brief section 7, SRS Fig 4.12).

The CHECK constraints make the privacy rules structural rather than a matter
of discipline: an IDENTIFIER field has nowhere to put readable text, a
discarded document has no key to decrypt anything with, and a rejected one
always says why.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    LargeBinary,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from finbot.domain.enums import DocumentStatus, DocumentType, FieldProtection, RejectionReason
from finbot.infrastructure.database.base import Base, TimestampsMixin

SHA256_HEX_LENGTH = 64
LAST_FOUR_LENGTH = 4
FIELD_NAME_MAX_LENGTH = 64
MIME_TYPE_MAX_LENGTH = 64
STORAGE_REF_MAX_LENGTH = 255


def _values_enum(enum_class: type[Any], name: str) -> Enum:
    return Enum(enum_class, name=name, values_callable=lambda members: [m.value for m in members])


document_type_enum = _values_enum(DocumentType, "document_type")
document_status_enum = _values_enum(DocumentStatus, "document_status")
rejection_reason_enum = _values_enum(RejectionReason, "rejection_reason")
field_protection_enum = _values_enum(FieldProtection, "field_protection")


class FinancialDocument(TimestampsMixin, Base):
    """An uploaded document; its bytes live encrypted in the blob store."""

    __tablename__ = "financial_documents"
    __table_args__ = (
        CheckConstraint(
            "(status = 'DISCARDED') = (discarded_at IS NOT NULL)", name="discarded_has_time"
        ),
        CheckConstraint(
            "status <> 'DISCARDED' OR (storage_ref IS NULL AND encrypted_data_key IS NULL)",
            name="discarded_has_no_key",
        ),
        CheckConstraint(
            "(status = 'REJECTED') = (rejection_reason IS NOT NULL)", name="rejected_has_reason"
        ),
        CheckConstraint(
            "confidence_score IS NULL OR confidence_score BETWEEN 0 AND 1",
            name="confidence_in_range",
        ),
        CheckConstraint("tax_year BETWEEN 2000 AND 2100", name="tax_year_in_range"),
        Index("ix_financial_documents_user_id_uploaded_at", "user_id", "uploaded_at"),
    )

    document_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False
    )
    document_type: Mapped[DocumentType] = mapped_column(document_type_enum, nullable=False)
    tax_year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(MIME_TYPE_MAX_LENGTH), nullable=False)
    status: Mapped[DocumentStatus] = mapped_column(document_status_enum, nullable=False)
    confidence_score: Mapped[float | None] = mapped_column(Float)
    page_count: Mapped[int | None] = mapped_column(SmallInteger)
    rejection_reason: Mapped[RejectionReason | None] = mapped_column(rejection_reason_enum)
    storage_ref: Mapped[str | None] = mapped_column(String(STORAGE_REF_MAX_LENGTH))
    encrypted_data_key: Mapped[bytes | None] = mapped_column(LargeBinary)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    discarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ExtractedField(TimestampsMixin, Base):
    """One value read from a document, with its correction kept beside it."""

    __tablename__ = "extracted_fields"
    __table_args__ = (
        UniqueConstraint("document_id", "field_name", name="uq_extracted_fields_document_field"),
        CheckConstraint("confidence BETWEEN 0 AND 1", name="confidence_in_range"),
        CheckConstraint(
            "protection <> 'PLAIN' OR (num_nonnulls(original_digest, original_last4,"
            " corrected_digest, corrected_last4, original_ciphertext, corrected_ciphertext) = 0)",
            name="plain_holds_text_only",
        ),
        CheckConstraint(
            "protection <> 'IDENTIFIER' OR (num_nonnulls(original_value, corrected_value,"
            " original_ciphertext, corrected_ciphertext) = 0"
            " AND (original_digest IS NULL) = (original_last4 IS NULL)"
            " AND (corrected_digest IS NULL) = (corrected_last4 IS NULL))",
            name="identifier_holds_digest_only",
        ),
        CheckConstraint(
            "protection <> 'ENCRYPTED' OR (num_nonnulls(original_value, corrected_value,"
            " original_digest, original_last4, corrected_digest, corrected_last4) = 0)",
            name="encrypted_holds_ciphertext_only",
        ),
    )

    field_id: Mapped[UUID] = mapped_column(primary_key=True)
    document_id: Mapped[UUID] = mapped_column(
        ForeignKey("financial_documents.document_id", ondelete="CASCADE"), nullable=False
    )
    field_name: Mapped[str] = mapped_column(String(FIELD_NAME_MAX_LENGTH), nullable=False)
    protection: Mapped[FieldProtection] = mapped_column(field_protection_enum, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    is_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    source_region: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    validation_issues: Mapped[list[dict[str, str]]] = mapped_column(JSONB, nullable=False)
    original_value: Mapped[str | None] = mapped_column(Text)
    corrected_value: Mapped[str | None] = mapped_column(Text)
    original_digest: Mapped[str | None] = mapped_column(CHAR(SHA256_HEX_LENGTH))
    original_last4: Mapped[str | None] = mapped_column(String(LAST_FOUR_LENGTH))
    corrected_digest: Mapped[str | None] = mapped_column(CHAR(SHA256_HEX_LENGTH))
    corrected_last4: Mapped[str | None] = mapped_column(String(LAST_FOUR_LENGTH))
    original_ciphertext: Mapped[bytes | None] = mapped_column(LargeBinary)
    corrected_ciphertext: Mapped[bytes | None] = mapped_column(LargeBinary)
