"""Engine and session factory, built once at the composition root."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

POOL_SIZE = 10
POOL_MAX_OVERFLOW = 10


def build_engine(database_url: str) -> AsyncEngine:
    """Pooled async engine; ``pool_pre_ping`` survives database restarts."""
    return create_async_engine(
        database_url, pool_size=POOL_SIZE, max_overflow=POOL_MAX_OVERFLOW, pool_pre_ping=True
    )


def build_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Sessions do not expire objects on commit; ORM rows never outlive a unit of work anyway."""
    return async_sessionmaker(engine, expire_on_commit=False)
