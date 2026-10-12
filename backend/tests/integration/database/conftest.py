"""A real, migrated PostgreSQL for repository and migration tests (never mocked)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from finbot.infrastructure.database.session import build_engine, build_session_factory

BACKEND_ROOT = Path(__file__).resolve().parents[3]


def alembic_config(database_url: str) -> Config:
    """Point Alembic at the test database without touching any environment variable."""
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    config.set_main_option("sqlalchemy.url", database_url)
    config.attributes["configure_logging"] = False
    return config


@pytest.fixture(scope="session")
def migrated_database_url(postgres_url: str) -> str:
    """Upgrade, downgrade fully, then upgrade again: every migration is reversible."""
    config = alembic_config(postgres_url)
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    return postgres_url


@pytest.fixture
async def engine(migrated_database_url: str) -> AsyncIterator[AsyncEngine]:
    database_engine = build_engine(migrated_database_url)
    yield database_engine
    await database_engine.dispose()


@pytest.fixture
def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return build_session_factory(engine)
