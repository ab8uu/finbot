"""Reasoning schema: tax questions, calculations, citations, verification results (M5).

``job_type`` gains the question and calculation jobs. ``run_status`` (from
M3) is reused for the questions' and calculations' own processing status.

Revision ID: 0006_reasoning
Revises: 0005_knowledge_base
Create Date: 2026-10-19 12:00:00.000000+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_reasoning"
down_revision: str | None = "0005_knowledge_base"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NEW_JOB_TYPES = ("TAX_QUERY", "TAX_CALCULATION")
_M4_JOB_TYPES = ("DOCUMENT_INGESTION", "TRANSACTION_IMPORT", "RECONCILIATION")
_ENUM_TYPES = (
    "query_language",
    "support_status",
    "query_outcome",
    "effective_date_source",
    "retrieval_mode",
    "calculation_outcome",
)
_RUN_STATUS = postgresql.ENUM(
    "QUEUED", "RUNNING", "COMPLETED", "FAILED", name="run_status", create_type=False
)


def _timestamps() -> list[sa.Column[object]]:
    return [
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
    ]


def upgrade() -> None:
    for job_type in _NEW_JOB_TYPES:
        op.execute(f"ALTER TYPE job_type ADD VALUE IF NOT EXISTS '{job_type}'")
    support_status = sa.Enum("SUPPORTED", "ESCALATED", name="support_status")
    op.create_table(
        "tax_queries",
        sa.Column("query_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=True),
        sa.Column("sealed_question", sa.LargeBinary(), nullable=True),
        sa.Column("wrapped_question_key", sa.LargeBinary(), nullable=True),
        sa.Column("wants_calculation", sa.Boolean(), nullable=False),
        sa.Column("question_english", sa.Text(), nullable=True),
        sa.Column("answer_text", sa.Text(), nullable=True),
        sa.Column(
            "language", sa.Enum("EN", "UR", "ROMAN_UR", name="query_language"), nullable=True
        ),
        sa.Column("tax_year", sa.Integer(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("support_status", support_status, nullable=True),
        sa.Column(
            "outcome",
            sa.Enum(
                "ANSWERED",
                "ESCALATED_UNSUPPORTED",
                "OUT_OF_SCOPE",
                "EVIDENCE_ONLY",
                "DEGRADED_RETRIEVAL",
                name="query_outcome",
            ),
            nullable=True,
        ),
        sa.Column("effective_date", sa.Date(), nullable=True),
        sa.Column(
            "effective_date_source",
            sa.Enum(
                "TRANSACTION_DATE",
                "SELECTED_TAX_YEAR",
                "DOCUMENT_TAX_YEAR",
                "CURRENT_TAX_YEAR",
                name="effective_date_source",
            ),
            nullable=True,
        ),
        sa.Column(
            "retrieval_mode",
            sa.Enum("FULL", "DEGRADED_NO_VECTOR", "DEGRADED_NO_GRAPH", name="retrieval_mode"),
            nullable=True,
        ),
        sa.Column("escalation_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("status", _RUN_STATUS, nullable=False),
        sa.Column("asked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_reason", sa.String(length=64), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "(status = 'COMPLETED') = (outcome IS NOT NULL)",
            name=op.f("ck_tax_queries_completed_has_outcome"),
        ),
        sa.CheckConstraint(
            "(status = 'FAILED') = (failure_reason IS NOT NULL)",
            name=op.f("ck_tax_queries_failed_has_reason"),
        ),
        sa.CheckConstraint(
            "answer_text IS NULL OR support_status = 'SUPPORTED'",
            name=op.f("ck_tax_queries_only_verified_answers"),
        ),
        sa.CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name=op.f("ck_tax_queries_confidence_in_range"),
        ),
        sa.CheckConstraint(
            "(sealed_question IS NULL) = (wrapped_question_key IS NULL)",
            name=op.f("ck_tax_queries_sealed_with_key"),
        ),
        sa.CheckConstraint(
            "sealed_question IS NULL OR question_text IS NULL",
            name=op.f("ck_tax_queries_sealed_until_masked"),
        ),
        sa.CheckConstraint(
            "sealed_question IS NULL OR status IN ('QUEUED', 'RUNNING')",
            name=op.f("ck_tax_queries_sealed_only_while_pending"),
        ),
        sa.CheckConstraint(
            "status <> 'COMPLETED' OR question_text IS NOT NULL",
            name=op.f("ck_tax_queries_answered_when_masked"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.user_id"],
            name=op.f("fk_tax_queries_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("query_id", name=op.f("pk_tax_queries")),
    )
    op.create_index("ix_tax_queries_user_id_asked_at", "tax_queries", ["user_id", "asked_at"])
    op.create_index("ix_tax_queries_conversation_id", "tax_queries", ["conversation_id"])
    op.create_table(
        "tax_calculations",
        sa.Column("calculation_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("rule_id", sa.String(length=64), nullable=False),
        sa.Column("rule_version", sa.String(length=64), nullable=True),
        sa.Column("tax_year", sa.Integer(), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=True),
        sa.Column("input_values", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("result", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("balance", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("steps", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "outcome",
            sa.Enum("CALCULATED", "UNEXPLAINED", "DECLINED", name="calculation_outcome"),
            nullable=True,
        ),
        sa.Column("explanation_text", sa.Text(), nullable=True),
        sa.Column("escalation_payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("status", _RUN_STATUS, nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failure_reason", sa.String(length=64), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(
            "(status = 'COMPLETED') = (outcome IS NOT NULL)",
            name=op.f("ck_tax_calculations_completed_has_outcome"),
        ),
        sa.CheckConstraint(
            "(status = 'FAILED') = (failure_reason IS NOT NULL)",
            name=op.f("ck_tax_calculations_failed_has_reason"),
        ),
        sa.CheckConstraint(
            "outcome IS NULL OR outcome = 'DECLINED'"
            " OR (result IS NOT NULL AND rule_version IS NOT NULL)",
            name=op.f("ck_tax_calculations_calculated_has_result_and_version"),
        ),
        sa.CheckConstraint(
            "explanation_text IS NULL OR outcome = 'CALCULATED'",
            name=op.f("ck_tax_calculations_only_verified_explanations"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.user_id"],
            name=op.f("fk_tax_calculations_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("calculation_id", name=op.f("pk_tax_calculations")),
    )
    op.create_index(
        "ix_tax_calculations_user_id_requested_at", "tax_calculations", ["user_id", "requested_at"]
    )
    op.create_table(
        "query_citations",
        sa.Column("query_id", sa.Uuid(), nullable=False),
        sa.Column("evidence_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["evidence_id"],
            ["retrieved_evidence.evidence_id"],
            name=op.f("fk_query_citations_evidence_id_retrieved_evidence"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["query_id"],
            ["tax_queries.query_id"],
            name=op.f("fk_query_citations_query_id_tax_queries"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("query_id", "evidence_id", name=op.f("pk_query_citations")),
    )
    op.create_table(
        "calculation_citations",
        sa.Column("calculation_id", sa.Uuid(), nullable=False),
        sa.Column("evidence_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["calculation_id"],
            ["tax_calculations.calculation_id"],
            name=op.f("fk_calculation_citations_calculation_id_tax_calculations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["evidence_id"],
            ["retrieved_evidence.evidence_id"],
            name=op.f("fk_calculation_citations_evidence_id_retrieved_evidence"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint(
            "calculation_id", "evidence_id", name=op.f("pk_calculation_citations")
        ),
    )
    op.create_table(
        "verification_results",
        sa.Column("result_id", sa.Uuid(), nullable=False),
        sa.Column("query_id", sa.Uuid(), nullable=True),
        sa.Column("calculation_id", sa.Uuid(), nullable=True),
        sa.Column(
            "support_status",
            postgresql.ENUM(name="support_status", create_type=False),
            nullable=False,
        ),
        sa.Column("verification_notes", sa.Text(), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "num_nonnulls(query_id, calculation_id) = 1",
            name=op.f("ck_verification_results_exactly_one_subject"),
        ),
        sa.ForeignKeyConstraint(
            ["calculation_id"],
            ["tax_calculations.calculation_id"],
            name=op.f("fk_verification_results_calculation_id_tax_calculations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["query_id"],
            ["tax_queries.query_id"],
            name=op.f("fk_verification_results_query_id_tax_queries"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("result_id", name=op.f("pk_verification_results")),
    )
    op.create_index(op.f("ix_verification_results_query_id"), "verification_results", ["query_id"])
    op.create_index(
        op.f("ix_verification_results_calculation_id"), "verification_results", ["calculation_id"]
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_verification_results_calculation_id"), table_name="verification_results")
    op.drop_index(op.f("ix_verification_results_query_id"), table_name="verification_results")
    op.drop_table("verification_results")
    op.drop_table("calculation_citations")
    op.drop_table("query_citations")
    op.drop_index("ix_tax_calculations_user_id_requested_at", table_name="tax_calculations")
    op.drop_table("tax_calculations")
    op.drop_index("ix_tax_queries_conversation_id", table_name="tax_queries")
    op.drop_index("ix_tax_queries_user_id_asked_at", table_name="tax_queries")
    op.drop_table("tax_queries")
    for enum_name in _ENUM_TYPES:
        sa.Enum(name=enum_name).drop(op.get_bind(), checkfirst=True)
    _restore_m4_job_types()


def _restore_m4_job_types() -> None:
    """PostgreSQL cannot drop an enum value, so the type is rebuilt without them."""
    op.execute("DELETE FROM jobs WHERE job_type::text IN ('TAX_QUERY', 'TAX_CALCULATION')")
    op.execute("ALTER TYPE job_type RENAME TO job_type_m4")
    sa.Enum(*_M4_JOB_TYPES, name="job_type").create(op.get_bind())
    op.execute(
        "ALTER TABLE jobs ALTER COLUMN job_type TYPE job_type USING job_type::text::job_type"
    )
    op.execute("DROP TYPE job_type_m4")
