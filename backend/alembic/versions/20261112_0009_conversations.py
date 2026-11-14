"""Conversations as their own rows, and the work linked to them (chat-first UI).

A chat may now begin with an uploaded document, before any question, so a
conversation needs a row of its own; documents, imports, reconciliation runs
and calculations started from its chat box are linked to it as items.
Existing questions are backfilled into conversations, then tied to them by a
foreign key.

Revision ID: 0009_conversations
Revises: 0008_aligned_records
Create Date: 2026-11-12
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0009_conversations"
down_revision: str | None = "0008_aligned_records"
branch_labels: str | None = None
depends_on: str | None = None

_KINDS = ("DOCUMENT", "TRANSACTION_IMPORT", "RECONCILIATION_RUN", "TAX_CALCULATION")


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey(
                "users.user_id", ondelete="CASCADE", name="fk_conversations_user_id_users"
            ),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("conversation_id", name="pk_conversations"),
    )
    op.create_index(
        "ix_conversations_user_id_last_activity_at",
        "conversations",
        ["user_id", "last_activity_at"],
    )
    op.create_table(
        "conversation_items",
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column(
            "conversation_id",
            sa.Uuid(),
            sa.ForeignKey(
                "conversations.conversation_id",
                ondelete="CASCADE",
                name="fk_conversation_items_conversation_id_conversations",
            ),
            nullable=False,
        ),
        sa.Column("kind", sa.Enum(*_KINDS, name="conversation_item_kind"), nullable=False),
        sa.Column("subject_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("item_id", name="pk_conversation_items"),
        sa.UniqueConstraint("conversation_id", "kind", "subject_id", name="one_link_per_subject"),
    )
    op.create_index(
        "ix_conversation_items_conversation_id", "conversation_items", ["conversation_id"]
    )
    # Every conversation that already has questions, from its first to its latest one.
    op.execute(
        """
        INSERT INTO conversations (conversation_id, user_id, created_at, last_activity_at)
        SELECT conversation_id, min(user_id::text)::uuid, min(asked_at), max(asked_at)
        FROM tax_queries
        GROUP BY conversation_id
        """
    )
    op.create_foreign_key(
        "fk_tax_queries_conversation_id_conversations",
        "tax_queries",
        "conversations",
        ["conversation_id"],
        ["conversation_id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_tax_queries_conversation_id_conversations", "tax_queries", type_="foreignkey"
    )
    op.drop_index("ix_conversation_items_conversation_id", table_name="conversation_items")
    op.drop_table("conversation_items")
    op.drop_index("ix_conversations_user_id_last_activity_at", table_name="conversations")
    op.drop_table("conversations")
    sa.Enum(name="conversation_item_kind").drop(op.get_bind())
