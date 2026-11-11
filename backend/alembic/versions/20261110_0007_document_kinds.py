"""More document kinds (withholding certificates, invoices, statements) and JSON record files.

FR-DOC-01: the document_type enum gains the new kinds. Downgrading removes
documents of those kinds (and, by cascade, their fields) before restoring the
one-value enum, since a salary-certificate-only schema cannot hold them.

Revision ID: 0007_document_kinds
Revises: 0006_reasoning
Create Date: 2026-11-10
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision: str = "0007_document_kinds"
down_revision: str | None = "0006_reasoning"
branch_labels: str | None = None
depends_on: str | None = None

_NEW_KINDS = ("WITHHOLDING_CERTIFICATE", "INVOICE", "BANK_STATEMENT")


def upgrade() -> None:
    for kind in _NEW_KINDS:
        op.execute(f"ALTER TYPE document_type ADD VALUE IF NOT EXISTS '{kind}'")
    op.execute("ALTER TYPE import_file_format ADD VALUE IF NOT EXISTS 'JSON'")


def downgrade() -> None:
    op.execute("DELETE FROM transaction_imports WHERE file_format = 'JSON'")
    op.execute("ALTER TYPE import_file_format RENAME TO import_file_format_m6")
    sa.Enum("CSV", "XLSX", name="import_file_format").create(op.get_bind())
    op.execute(
        "ALTER TABLE transaction_imports ALTER COLUMN file_format TYPE import_file_format"
        " USING file_format::text::import_file_format"
    )
    op.execute("DROP TYPE import_file_format_m6")
    op.execute("DELETE FROM financial_documents WHERE document_type <> 'SALARY_CERTIFICATE'")
    op.execute("ALTER TYPE document_type RENAME TO document_type_m6")
    sa.Enum("SALARY_CERTIFICATE", name="document_type").create(op.get_bind())
    op.execute(
        "ALTER TABLE financial_documents ALTER COLUMN document_type TYPE document_type"
        " USING document_type::text::document_type"
    )
    op.execute("DROP TYPE document_type_m6")
