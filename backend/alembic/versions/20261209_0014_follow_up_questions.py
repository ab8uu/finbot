"""FinBot asks what it needs to know when a question leaves out facts the answer depends on.

Revision ID: 0014_follow_up_questions
Revises: 0013_detect_document_type
Create Date: 2026-12-09
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0014_follow_up_questions"
down_revision: str | None = "0013_detect_document_type"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column("tax_queries", sa.Column("follow_up_questions", JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column("tax_queries", "follow_up_questions")
