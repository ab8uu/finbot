"""Knowledge base schema: published versions and retrieved evidence (M4).

``knowledge_base_versions`` lets UC-12 tell which version is active (and
decline when none covers the date, E4.1); a partial unique index allows one
ACTIVE row. ``retrieved_evidence`` keeps each returned provision version and
its text for later audit (SRS 3.2.4); it may not outlive its version.

Revision ID: 0005_knowledge_base
Revises: 0004_reconciliation
Create Date: 2026-10-17 12:00:00.000000+00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_knowledge_base"
down_revision: str | None = "0004_reconciliation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "knowledge_base_versions",
        sa.Column("version_id", sa.Uuid(), nullable=False),
        sa.Column("label", sa.String(length=200), nullable=False),
        sa.Column(
            "status",
            sa.Enum("DRAFT", "ACTIVE", "RETIRED", name="knowledge_base_status"),
            nullable=False,
        ),
        sa.Column("coverage_start", sa.Date(), nullable=False),
        sa.Column("coverage_end", sa.Date(), nullable=False),
        sa.Column("corpus_digest", sa.String(length=64), nullable=False),
        sa.Column("embedding_model", sa.String(length=200), nullable=False),
        sa.Column("provision_count", sa.Integer(), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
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
            "coverage_start <= coverage_end",
            name=op.f("ck_knowledge_base_versions_coverage_in_order"),
        ),
        sa.CheckConstraint(
            "provision_count >= 0",
            name=op.f("ck_knowledge_base_versions_provision_count_non_negative"),
        ),
        sa.CheckConstraint(
            "(status = 'DRAFT') = (published_at IS NULL AND effective_date IS NULL)",
            name=op.f("ck_knowledge_base_versions_published_unless_draft"),
        ),
        sa.PrimaryKeyConstraint("version_id", name=op.f("pk_knowledge_base_versions")),
    )
    op.create_index(
        "uq_knowledge_base_versions_one_active",
        "knowledge_base_versions",
        ["status"],
        unique=True,
        postgresql_where=sa.text("status = 'ACTIVE'"),
    )
    op.create_index(
        "ix_knowledge_base_versions_corpus_digest",
        "knowledge_base_versions",
        ["corpus_digest"],
        unique=False,
    )
    op.create_table(
        "retrieved_evidence",
        sa.Column("evidence_id", sa.Uuid(), nullable=False),
        sa.Column("knowledge_base_version_id", sa.Uuid(), nullable=False),
        sa.Column("provision_version_id", sa.String(length=100), nullable=False),
        sa.Column("source_title", sa.String(length=200), nullable=False),
        sa.Column("section_ref", sa.String(length=300), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("snippet", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["knowledge_base_version_id"],
            ["knowledge_base_versions.version_id"],
            name="fk_retrieved_evidence_knowledge_base_version",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("evidence_id", name=op.f("pk_retrieved_evidence")),
        sa.UniqueConstraint(
            "knowledge_base_version_id",
            "provision_version_id",
            name="uq_retrieved_evidence_version_provision",
        ),
    )


def downgrade() -> None:
    op.drop_table("retrieved_evidence")
    op.drop_index("ix_knowledge_base_versions_corpus_digest", table_name="knowledge_base_versions")
    op.drop_index("uq_knowledge_base_versions_one_active", table_name="knowledge_base_versions")
    op.drop_table("knowledge_base_versions")
    sa.Enum(name="knowledge_base_status").drop(op.get_bind(), checkfirst=True)
