"""Chats the user renamed keep their own title.

Revision ID: 0010_conversation_titles
Revises: 0009_conversations
Create Date: 2026-11-12
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0010_conversation_titles"
down_revision: str | None = "0009_conversations"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column("conversations", sa.Column("title", sa.String(length=80), nullable=True))


def downgrade() -> None:
    op.drop_column("conversations", "title")
