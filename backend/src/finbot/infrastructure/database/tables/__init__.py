"""SQLAlchemy models, one module per table. They never leave the repository layer."""

from __future__ import annotations

import importlib

_TABLE_MODULES = (
    "finbot.infrastructure.database.tables.user",
    "finbot.infrastructure.database.tables.credentials",
    "finbot.infrastructure.database.tables.audit_log_entry",
    "finbot.infrastructure.database.tables.document",
    "finbot.infrastructure.database.tables.job",
    "finbot.infrastructure.database.tables.transaction",
    "finbot.infrastructure.database.tables.reconciliation",
    "finbot.infrastructure.database.tables.knowledge_base",
    "finbot.infrastructure.database.tables.tax",
)


def register_all_tables() -> None:
    """Import every table module so ``Base.metadata`` is complete (Alembic, schema tests)."""
    for module in _TABLE_MODULES:
        importlib.import_module(module)
