"""``transaction_imports`` and ``transaction_records`` (brief section 7, SRS Fig 4.13).

A record's narration, counterparty and reference can name people and
accounts, so they are stored only as ciphertext under the import's data key:
the table has no column that could hold them readable. The CHECK constraints
keep an import's lifecycle honest - a finished import holds no uploaded file,
and an import whose key is gone holds no rejected values either.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from finbot.domain.enums import ImportFileFormat, ImportStatus, MappingSource
from finbot.domain.models.transaction import MAX_CATEGORY_LENGTH, MAX_SOURCE_FILENAME_LENGTH
from finbot.infrastructure.database.base import Base, TimestampsMixin

SHA256_HEX_LENGTH = 64
STORAGE_REF_MAX_LENGTH = 255
FAILURE_REASON_MAX_LENGTH = 64
MONEY_PRECISION, MONEY_SCALE = 18, 2


def _values_enum(enum_class: type[Any], name: str) -> Enum:
    return Enum(enum_class, name=name, values_callable=lambda members: [m.value for m in members])


import_file_format_enum = _values_enum(ImportFileFormat, "import_file_format")
import_status_enum = _values_enum(ImportStatus, "import_status")
mapping_source_enum = _values_enum(MappingSource, "mapping_source")


class TransactionImport(TimestampsMixin, Base):
    """One uploaded record file. The row outlives its records (UC-03 A2.3)."""

    __tablename__ = "transaction_imports"
    __table_args__ = (
        CheckConstraint(
            "status = 'AWAITING_MAPPING' OR column_mapping IS NOT NULL"
            " OR status IN ('EXPIRED', 'CANCELLED')",
            name="mapped_once_past_mapping",
        ),
        CheckConstraint(
            "status IN ('AWAITING_MAPPING', 'IMPORTING') OR storage_ref IS NULL",
            name="finished_holds_no_file",
        ),
        CheckConstraint(
            "encrypted_data_key IS NOT NULL OR (storage_ref IS NULL AND rejected_values IS NULL)",
            name="no_key_no_content",
        ),
        CheckConstraint(
            "accepted_count >= 0 AND rejected_count >= 0"
            " AND processed_rows = accepted_count + rejected_count"
            " AND processed_rows <= total_rows",
            name="counts_add_up",
        ),
        CheckConstraint("total_rows >= 0", name="total_rows_non_negative"),
        Index("ix_transaction_imports_user_id_uploaded_at", "user_id", "uploaded_at"),
        Index("ix_transaction_imports_user_id_header_signature", "user_id", "header_signature"),
    )

    import_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False
    )
    source_filename: Mapped[str] = mapped_column(String(MAX_SOURCE_FILENAME_LENGTH), nullable=False)
    file_format: Mapped[ImportFileFormat] = mapped_column(import_file_format_enum, nullable=False)
    status: Mapped[ImportStatus] = mapped_column(import_status_enum, nullable=False)
    headers: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    header_signature: Mapped[str] = mapped_column(CHAR(SHA256_HEX_LENGTH), nullable=False)
    column_mapping: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    mapping_source: Mapped[MappingSource | None] = mapped_column(mapping_source_enum)
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    processed_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    accepted_count: Mapped[int] = mapped_column(Integer, nullable=False)
    rejected_count: Mapped[int] = mapped_column(Integer, nullable=False)
    rejected_rows: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    rejected_values: Mapped[bytes | None] = mapped_column(LargeBinary)
    storage_ref: Mapped[str | None] = mapped_column(String(STORAGE_REF_MAX_LENGTH))
    encrypted_data_key: Mapped[bytes | None] = mapped_column(LargeBinary)
    failure_reason: Mapped[str | None] = mapped_column(String(FAILURE_REASON_MAX_LENGTH))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TransactionRecord(TimestampsMixin, Base):
    """One accepted row; its free text is ciphertext only."""

    __tablename__ = "transaction_records"
    __table_args__ = (
        UniqueConstraint("import_id", "row_number", name="uq_transaction_records_import_row"),
        CheckConstraint("row_number >= 1", name="row_number_positive"),
        Index("ix_transaction_records_user_id_record_date", "user_id", "record_date"),
    )

    record_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False
    )
    import_id: Mapped[UUID] = mapped_column(
        ForeignKey("transaction_imports.import_id", ondelete="CASCADE"), nullable=False
    )
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    record_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(MONEY_PRECISION, MONEY_SCALE), nullable=False)
    category: Mapped[str | None] = mapped_column(String(MAX_CATEGORY_LENGTH))
    description_ciphertext: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    counterparty_ciphertext: Mapped[bytes | None] = mapped_column(LargeBinary)
    reference_ciphertext: Mapped[bytes | None] = mapped_column(LargeBinary)
