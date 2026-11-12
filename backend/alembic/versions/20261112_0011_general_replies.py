"""Messages that are not about tax law ("hello") get a general reply.

Adds the GENERAL_REPLY outcome, and lets such a reply be stored without a
verification verdict. Every other answer still needs a SUPPORTED verdict.

Revision ID: 0011_general_replies
Revises: 0010_conversation_titles
Create Date: 2026-11-12
"""

from __future__ import annotations

from alembic import op

revision: str = "0011_general_replies"
down_revision: str | None = "0010_conversation_titles"
branch_labels: str | None = None
depends_on: str | None = None

_CONSTRAINT = "ck_tax_queries_only_verified_answers"
_OLD = "answer_text IS NULL OR support_status = 'SUPPORTED'"
# A general reply never carries a verdict; every other answer needs a SUPPORTED one.
_NEW = (
    "CASE WHEN outcome = 'GENERAL_REPLY' THEN support_status IS NULL"
    " ELSE answer_text IS NULL OR support_status = 'SUPPORTED' END"
)


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE query_outcome ADD VALUE IF NOT EXISTS 'GENERAL_REPLY'")
    op.execute(f"ALTER TABLE tax_queries DROP CONSTRAINT {_CONSTRAINT}")
    op.execute(f"ALTER TABLE tax_queries ADD CONSTRAINT {_CONSTRAINT} CHECK ({_NEW})")


def downgrade() -> None:
    op.execute("DELETE FROM tax_queries WHERE outcome = 'GENERAL_REPLY'")
    op.execute(f"ALTER TABLE tax_queries DROP CONSTRAINT {_CONSTRAINT}")
    op.execute(f"ALTER TABLE tax_queries ADD CONSTRAINT {_CONSTRAINT} CHECK ({_OLD})")
    # PostgreSQL cannot drop an enum value; the unused GENERAL_REPLY stays in the type.
