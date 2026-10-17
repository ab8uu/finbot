"""Reconciliation schema: imports, records, runs, matches, findings (M3).

Record free text is stored only as ciphertext, so the table has no column that
could hold a narration or counterparty readable. The two join tables record
exactly what a run covered (UC-08 A2.11), and ``job_type`` gains the import
and reconciliation jobs.

Revision ID: 0004_reconciliation
Revises: 0003_documents
Create Date: 2026-10-14 13:00:09.601164+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_reconciliation"
down_revision: str | None = "0003_documents"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NEW_JOB_TYPES = ("TRANSACTION_IMPORT", "RECONCILIATION")
_M2_JOB_TYPES = ("DOCUMENT_INGESTION",)
_ENUM_TYPES = (
    "import_file_format",
    "import_status",
    "mapping_source",
    "run_status",
    "match_method",
    "match_class",
    "finding_type",
    "severity",
    "resolution_status",
)


def upgrade() -> None:
    for job_type in _NEW_JOB_TYPES:
        op.execute(f"ALTER TYPE job_type ADD VALUE IF NOT EXISTS '{job_type}'")
    op.create_table(
        "reconciliation_runs",
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("QUEUED", "RUNNING", "COMPLETED", "FAILED", name="run_status"),
            nullable=False,
        ),
        sa.Column("thresholds", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("record_count", sa.Integer(), nullable=False),
        sa.Column("entry_count", sa.Integer(), nullable=False),
        sa.Column("matched_count", sa.Integer(), nullable=False),
        sa.Column("finding_count", sa.Integer(), nullable=False),
        sa.Column("semantic_available", sa.Boolean(), nullable=True),
        sa.Column("failure_reason", sa.String(length=64), nullable=True),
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
            "(status = 'FAILED') = (failure_reason IS NOT NULL)",
            name=op.f("ck_reconciliation_runs_failed_has_reason"),
        ),
        sa.CheckConstraint(
            "(status IN ('COMPLETED', 'FAILED')) = (completed_at IS NOT NULL)",
            name=op.f("ck_reconciliation_runs_finished_has_time"),
        ),
        sa.CheckConstraint(
            "record_count >= 0 AND entry_count >= 0 AND matched_count >= 0 AND finding_count >= 0",
            name=op.f("ck_reconciliation_runs_counts_non_negative"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.user_id"],
            name=op.f("fk_reconciliation_runs_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("run_id", name=op.f("pk_reconciliation_runs")),
    )
    op.create_index(
        "ix_reconciliation_runs_user_id_requested_at",
        "reconciliation_runs",
        ["user_id", "requested_at"],
        unique=False,
    )
    op.create_table(
        "transaction_imports",
        sa.Column("import_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("source_filename", sa.String(length=255), nullable=False),
        sa.Column("file_format", sa.Enum("CSV", "XLSX", name="import_file_format"), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "AWAITING_MAPPING",
                "IMPORTING",
                "IMPORTED",
                "FAILED",
                "EXPIRED",
                "CANCELLED",
                name="import_status",
            ),
            nullable=False,
        ),
        sa.Column("headers", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("header_signature", sa.CHAR(length=64), nullable=False),
        sa.Column("column_mapping", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "mapping_source",
            sa.Enum("SUGGESTED", "PREVIOUS_IMPORT", name="mapping_source"),
            nullable=True,
        ),
        sa.Column("total_rows", sa.Integer(), nullable=False),
        sa.Column("processed_rows", sa.Integer(), nullable=False),
        sa.Column("accepted_count", sa.Integer(), nullable=False),
        sa.Column("rejected_count", sa.Integer(), nullable=False),
        sa.Column("rejected_rows", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("rejected_values", sa.LargeBinary(), nullable=True),
        sa.Column("storage_ref", sa.String(length=255), nullable=True),
        sa.Column("encrypted_data_key", sa.LargeBinary(), nullable=True),
        sa.Column("failure_reason", sa.String(length=64), nullable=True),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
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
                "status = 'AWAITING_MAPPING' OR column_mapping IS NOT NULL"
                " OR status IN ('EXPIRED', 'CANCELLED')"
            ),
            name=op.f("ck_transaction_imports_mapped_once_past_mapping"),
        ),
        sa.CheckConstraint(
            "status IN ('AWAITING_MAPPING', 'IMPORTING') OR storage_ref IS NULL",
            name=op.f("ck_transaction_imports_finished_holds_no_file"),
        ),
        sa.CheckConstraint(
            (
                "accepted_count >= 0 AND rejected_count >= 0"
                " AND processed_rows = accepted_count + rejected_count"
                " AND processed_rows <= total_rows"
            ),
            name=op.f("ck_transaction_imports_counts_add_up"),
        ),
        sa.CheckConstraint(
            "encrypted_data_key IS NOT NULL OR (storage_ref IS NULL AND rejected_values IS NULL)",
            name=op.f("ck_transaction_imports_no_key_no_content"),
        ),
        sa.CheckConstraint(
            "total_rows >= 0", name=op.f("ck_transaction_imports_total_rows_non_negative")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.user_id"],
            name=op.f("fk_transaction_imports_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("import_id", name=op.f("pk_transaction_imports")),
    )
    op.create_index(
        "ix_transaction_imports_user_id_header_signature",
        "transaction_imports",
        ["user_id", "header_signature"],
        unique=False,
    )
    op.create_index(
        "ix_transaction_imports_user_id_uploaded_at",
        "transaction_imports",
        ["user_id", "uploaded_at"],
        unique=False,
    )
    op.create_table(
        "discrepancy_findings",
        sa.Column("finding_id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column(
            "finding_type",
            sa.Enum(
                "MISSING",
                "DUPLICATE",
                "INCONSISTENT_AMOUNT",
                "TAX_FIELD_MISMATCH",
                "UNUSUAL_PATTERN",
                name="finding_type",
            ),
            nullable=False,
        ),
        sa.Column("severity", sa.Enum("HIGH", "MEDIUM", "LOW", name="severity"), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("comparison", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("left_ref", sa.String(length=100), nullable=True),
        sa.Column("record_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "match_method",
            sa.Enum("EXACT", "FUZZY", "SEMANTIC", name="match_method"),
            nullable=True,
        ),
        sa.Column("match_score", sa.Float(), nullable=True),
        sa.Column("explained", sa.Boolean(), nullable=False),
        sa.Column(
            "resolution_status",
            sa.Enum("OPEN", "RESOLVED", "ACCEPTED", "ESCALATED", name="resolution_status"),
            nullable=False,
        ),
        sa.Column("resolution_reason", sa.String(length=1000), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("escalation_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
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
            "(resolution_status = 'OPEN') = (decided_at IS NULL)",
            name=op.f("ck_discrepancy_findings_decided_has_time"),
        ),
        sa.CheckConstraint(
            (
                "resolution_status <> 'ACCEPTED' OR resolution_reason IS NOT NULL"
                " OR description IS NULL"
            ),
            name=op.f("ck_discrepancy_findings_accepted_has_reason"),
        ),
        sa.CheckConstraint(
            (
                "resolution_status <> 'ESCALATED' OR escalation_payload IS NOT NULL"
                " OR description IS NULL"
            ),
            name=op.f("ck_discrepancy_findings_escalated_has_payload"),
        ),
        sa.CheckConstraint(
            "confidence BETWEEN 0 AND 1", name=op.f("ck_discrepancy_findings_confidence_in_range")
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["reconciliation_runs.run_id"],
            name=op.f("fk_discrepancy_findings_run_id_reconciliation_runs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("finding_id", name=op.f("pk_discrepancy_findings")),
    )
    op.create_index(
        "ix_discrepancy_findings_run_id", "discrepancy_findings", ["run_id"], unique=False
    )
    op.create_table(
        "match_results",
        sa.Column("match_id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("left_ref", sa.String(length=100), nullable=False),
        sa.Column("right_ref", sa.String(length=100), nullable=False),
        sa.Column(
            "match_method",
            sa.Enum("EXACT", "FUZZY", "SEMANTIC", name="match_method"),
            nullable=False,
        ),
        sa.Column(
            "match_class",
            sa.Enum("MATCHED", "PROBABLE", "UNMATCHED", name="match_class"),
            nullable=False,
        ),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("reasons", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("is_selected", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "NOT is_selected OR match_class <> 'UNMATCHED'",
            name=op.f("ck_match_results_selected_is_matched"),
        ),
        sa.CheckConstraint("score BETWEEN 0 AND 1", name=op.f("ck_match_results_score_in_range")),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["reconciliation_runs.run_id"],
            name=op.f("fk_match_results_run_id_reconciliation_runs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("match_id", name=op.f("pk_match_results")),
    )
    op.create_index("ix_match_results_run_id", "match_results", ["run_id"], unique=False)
    op.create_table(
        "reconciliation_run_documents",
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["financial_documents.document_id"],
            name=op.f("fk_reconciliation_run_documents_document_id_financial_documents"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["reconciliation_runs.run_id"],
            name=op.f("fk_reconciliation_run_documents_run_id_reconciliation_runs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "run_id", "document_id", name=op.f("pk_reconciliation_run_documents")
        ),
    )
    op.create_table(
        "reconciliation_run_imports",
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("import_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["import_id"],
            ["transaction_imports.import_id"],
            name=op.f("fk_reconciliation_run_imports_import_id_transaction_imports"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["reconciliation_runs.run_id"],
            name=op.f("fk_reconciliation_run_imports_run_id_reconciliation_runs"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("run_id", "import_id", name=op.f("pk_reconciliation_run_imports")),
    )
    op.create_table(
        "transaction_records",
        sa.Column("record_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("import_id", sa.Uuid(), nullable=False),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("record_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=True),
        sa.Column("description_ciphertext", sa.LargeBinary(), nullable=False),
        sa.Column("counterparty_ciphertext", sa.LargeBinary(), nullable=True),
        sa.Column("reference_ciphertext", sa.LargeBinary(), nullable=True),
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
            "row_number >= 1", name=op.f("ck_transaction_records_row_number_positive")
        ),
        sa.ForeignKeyConstraint(
            ["import_id"],
            ["transaction_imports.import_id"],
            name=op.f("fk_transaction_records_import_id_transaction_imports"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.user_id"],
            name=op.f("fk_transaction_records_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("record_id", name=op.f("pk_transaction_records")),
        sa.UniqueConstraint("import_id", "row_number", name="uq_transaction_records_import_row"),
    )
    op.create_index(
        "ix_transaction_records_user_id_record_date",
        "transaction_records",
        ["user_id", "record_date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_transaction_records_user_id_record_date", table_name="transaction_records")
    op.drop_table("transaction_records")
    op.drop_table("reconciliation_run_imports")
    op.drop_table("reconciliation_run_documents")
    op.drop_index("ix_match_results_run_id", table_name="match_results")
    op.drop_table("match_results")
    op.drop_index("ix_discrepancy_findings_run_id", table_name="discrepancy_findings")
    op.drop_table("discrepancy_findings")
    op.drop_index("ix_transaction_imports_user_id_uploaded_at", table_name="transaction_imports")
    op.drop_index(
        "ix_transaction_imports_user_id_header_signature", table_name="transaction_imports"
    )
    op.drop_table("transaction_imports")
    op.drop_index("ix_reconciliation_runs_user_id_requested_at", table_name="reconciliation_runs")
    op.drop_table("reconciliation_runs")
    for enum_name in _ENUM_TYPES:
        sa.Enum(name=enum_name).drop(op.get_bind(), checkfirst=True)
    _restore_m2_job_types()


def _restore_m2_job_types() -> None:
    """PostgreSQL cannot drop an enum value, so the type is rebuilt without them."""
    op.execute("DELETE FROM jobs WHERE job_type::text IN ('TRANSACTION_IMPORT', 'RECONCILIATION')")
    op.execute("ALTER TYPE job_type RENAME TO job_type_m3")
    sa.Enum(*_M2_JOB_TYPES, name="job_type").create(op.get_bind())
    op.execute(
        "ALTER TABLE jobs ALTER COLUMN job_type TYPE job_type USING job_type::text::job_type"
    )
    op.execute("DROP TYPE job_type_m3")
