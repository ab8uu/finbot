"""Documents uploaded without a kind: FinBot detects the kind while reading them.

Revision ID: 0013_detect_document_type
Revises: 0012_user_suspension
Create Date: 2026-12-09
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0013_detect_document_type"
down_revision: str | None = "0012_user_suspension"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column(
        "financial_documents",
        sa.Column("detect_type", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("financial_documents", "detect_type")
