"""Alembic migration environment (async, SQLAlchemy 2.x).

Every schema change is a migration; ``create_all`` is never used outside tests.
The URL comes from ``sqlalchemy.url`` when a caller sets it (the integration
tests do), otherwise from FINBOT_DATABASE_URL - never from alembic.ini.
"""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from finbot.config import DatabaseSettings
from finbot.infrastructure.database.base import Base
from finbot.infrastructure.database.tables import register_all_tables

config = context.config
if config.config_file_name is not None and config.attributes.get("configure_logging", True):
    fileConfig(config.config_file_name)

register_all_tables()
target_metadata = Base.metadata


def _database_url() -> str:
    explicit = config.get_main_option("sqlalchemy.url")
    if explicit:
        return explicit
    return DatabaseSettings().database_url.get_secret_value()  # type: ignore[call-arg]


def run_migrations_offline() -> None:
    """Emit SQL to stdout without a live connection (for review before applying)."""
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def _run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Apply migrations over an async connection."""
    engine = create_async_engine(_database_url())
    try:
        async with engine.connect() as connection:
            await connection.run_sync(_run_migrations)
    finally:
        # A failing migration must still close its pooled socket.
        await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
