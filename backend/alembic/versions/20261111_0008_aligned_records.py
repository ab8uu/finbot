"""Reconciliation runs count records aligned across sources (FR-REC-01).

Revision ID: 0008_aligned_records
Revises: 0007_document_kinds
Create Date: 2026-11-11
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0008_aligned_records"
down_revision: str | None = "0007_document_kinds"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column(
        "reconciliation_runs",
        sa.Column("aligned_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.create_check_constraint(
        "ck_reconciliation_runs_aligned_non_negative", "reconciliation_runs", "aligned_count >= 0"
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_reconciliation_runs_aligned_non_negative", "reconciliation_runs", type_="check"
    )
    op.drop_column("reconciliation_runs", "aligned_count")
