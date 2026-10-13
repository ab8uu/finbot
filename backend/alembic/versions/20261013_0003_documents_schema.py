"""Documents schema: financial_documents, extracted_fields, jobs (M2).

The CHECK constraints enforce the privacy rules of brief sections 7 and 8 in
the database itself: an identifier field has no column that could hold
readable text, and a discarded document keeps no key.

Revision ID: 0003_documents
Revises: 0002_seed_admin
Create Date: 2026-10-13 09:29:13.549295+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_documents"
down_revision: str | None = "0002_seed_admin"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ENUM_TYPES = (
    "document_type",
    "document_status",
    "rejection_reason",
    "field_protection",
    "job_type",
    "job_status",
)


def upgrade() -> None:
    op.create_table(
        "financial_documents",
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "document_type", sa.Enum("SALARY_CERTIFICATE", name="document_type"), nullable=False
        ),
        sa.Column("tax_year", sa.SmallInteger(), nullable=False),
        sa.Column("mime_type", sa.String(length=64), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "UPLOADED",
                "MASKED",
                "EXTRACTING",
                "NEEDS_REVIEW",
                "EXTRACTED",
                "REJECTED",
                "DISCARDED",
                name="document_status",
            ),
            nullable=False,
        ),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column("page_count", sa.SmallInteger(), nullable=True),
        sa.Column(
            "rejection_reason",
            sa.Enum(
                "unreadable_file",
                "image_quality_too_low",
                "unsupported_document_type",
                "ocr_failed",
                "masking_failed",
                "processing_failed",
                name="rejection_reason",
            ),
            nullable=True,
        ),
        sa.Column("storage_ref", sa.String(length=255), nullable=True),
        sa.Column("encrypted_data_key", sa.LargeBinary(), nullable=True),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("discarded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(status = 'DISCARDED') = (discarded_at IS NOT NULL)",
            name=op.f("ck_financial_documents_discarded_has_time"),
        ),
        sa.CheckConstraint(
            "(status = 'REJECTED') = (rejection_reason IS NOT NULL)",
            name=op.f("ck_financial_documents_rejected_has_reason"),
        ),
        sa.CheckConstraint(
            "status <> 'DISCARDED' OR (storage_ref IS NULL AND encrypted_data_key IS NULL)",
            name=op.f("ck_financial_documents_discarded_has_no_key"),
        ),
        sa.CheckConstraint(
            "confidence_score IS NULL OR confidence_score BETWEEN 0 AND 1",
            name=op.f("ck_financial_documents_confidence_in_range"),
        ),
        sa.CheckConstraint(
            "tax_year BETWEEN 2000 AND 2100", name=op.f("ck_financial_documents_tax_year_in_range")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.user_id"],
            name=op.f("fk_financial_documents_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("document_id", name=op.f("pk_financial_documents")),
    )
    op.create_index(
        "ix_financial_documents_user_id_uploaded_at",
        "financial_documents",
        ["user_id", "uploaded_at"],
        unique=False,
    )
    op.create_table(
        "jobs",
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("job_type", sa.Enum("DOCUMENT_INGESTION", name="job_type"), nullable=False),
        sa.Column("subject_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("QUEUED", "RUNNING", "SUCCEEDED", "FAILED", name="job_status"),
            nullable=False,
        ),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("queued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("attempt_count >= 0", name=op.f("ck_jobs_attempt_count_non_negative")),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.user_id"], name=op.f("fk_jobs_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("job_id", name=op.f("pk_jobs")),
    )
    op.create_index("ix_jobs_subject_id", "jobs", ["subject_id"], unique=False)
    op.create_index("ix_jobs_user_id_status", "jobs", ["user_id", "status"], unique=False)
    op.create_table(
        "extracted_fields",
        sa.Column("field_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("field_name", sa.String(length=64), nullable=False),
        sa.Column(
            "protection",
            sa.Enum("PLAIN", "IDENTIFIER", "ENCRYPTED", name="field_protection"),
            nullable=False,
        ),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("is_confirmed", sa.Boolean(), nullable=False),
        sa.Column("source_region", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("validation_issues", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("original_value", sa.Text(), nullable=True),
        sa.Column("corrected_value", sa.Text(), nullable=True),
        sa.Column("original_digest", sa.CHAR(length=64), nullable=True),
        sa.Column("original_last4", sa.String(length=4), nullable=True),
        sa.Column("corrected_digest", sa.CHAR(length=64), nullable=True),
        sa.Column("corrected_last4", sa.String(length=4), nullable=True),
        sa.Column("original_ciphertext", sa.LargeBinary(), nullable=True),
        sa.Column("corrected_ciphertext", sa.LargeBinary(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            (
                "protection <> 'ENCRYPTED' OR (num_nonnulls(original_value, corrected_value, "
                "original_digest, original_last4, corrected_digest, corrected_last4) = 0)"
            ),
            name=op.f("ck_extracted_fields_encrypted_holds_ciphertext_only"),
        ),
        sa.CheckConstraint(
            (
                "protection <> 'IDENTIFIER' OR (num_nonnulls(original_value, corrected_value, "
                "original_ciphertext, corrected_ciphertext) = 0 AND (original_digest IS NULL) = "
                "(original_last4 IS NULL) AND (corrected_digest IS NULL) = (corrected_last4 IS "
                "NULL))"
            ),
            name=op.f("ck_extracted_fields_identifier_holds_digest_only"),
        ),
        sa.CheckConstraint(
            (
                "protection <> 'PLAIN' OR (num_nonnulls(original_digest, original_last4, "
                "corrected_digest, corrected_last4, original_ciphertext, corrected_ciphertext) "
                "= 0)"
            ),
            name=op.f("ck_extracted_fields_plain_holds_text_only"),
        ),
        sa.CheckConstraint(
            "confidence BETWEEN 0 AND 1", name=op.f("ck_extracted_fields_confidence_in_range")
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["financial_documents.document_id"],
            name=op.f("fk_extracted_fields_document_id_financial_documents"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("field_id", name=op.f("pk_extracted_fields")),
        sa.UniqueConstraint("document_id", "field_name", name="uq_extracted_fields_document_field"),
    )


def downgrade() -> None:
    op.drop_table("extracted_fields")
    op.drop_index("ix_jobs_user_id_status", table_name="jobs")
    op.drop_index("ix_jobs_subject_id", table_name="jobs")
    op.drop_table("jobs")
    op.drop_index("ix_financial_documents_user_id_uploaded_at", table_name="financial_documents")
    op.drop_table("financial_documents")
    for enum_name in _ENUM_TYPES:
        sa.Enum(name=enum_name).drop(op.get_bind(), checkfirst=True)
