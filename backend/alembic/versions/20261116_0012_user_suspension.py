"""A Platform Admin can suspend an account (admin dashboard).

Revision ID: 0012_user_suspension
Revises: 0011_general_replies
Create Date: 2026-11-16
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0012_user_suspension"
down_revision: str | None = "0011_general_replies"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "suspended_at")
