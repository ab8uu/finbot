from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine

from finbot.infrastructure.database.base import Base
from finbot.infrastructure.database.tables import register_all_tables

pytestmark = pytest.mark.integration

NOW = datetime(2026, 10, 12, tzinfo=UTC)


async def _insert_user(engine: AsyncEngine, email: str) -> str:
    user_id = str(uuid4())
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "INSERT INTO users (user_id, full_name, email, password_hash, role)"
                " VALUES (:id, 'Schema Test', :email, 'x', 'CITIZEN')"
            ),
            {"id": user_id, "email": email},
        )
    return user_id


async def _insert_audit(engine: AsyncEngine, actor_id: str) -> str:
    entry_id = str(uuid4())
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "INSERT INTO audit_log_entries (entry_id, actor_id, action, timestamp)"
                " VALUES (:id, :actor, 'account.registered', :ts)"
            ),
            {"id": entry_id, "actor": actor_id, "ts": NOW},
        )
    return entry_id


async def test_migrations_produce_exactly_the_orm_schema(engine: AsyncEngine) -> None:
    register_all_tables()

    async with engine.connect() as connection:
        differences = await connection.run_sync(
            lambda sync: compare_metadata(MigrationContext.configure(sync), Base.metadata)
        )

    assert differences == []


async def test_upper_case_email_is_refused_by_the_database(engine: AsyncEngine) -> None:
    with pytest.raises(IntegrityError, match="email_is_lowercase"):
        await _insert_user(engine, f"Mixed.{uuid4().hex}@Example.test")


async def test_duplicate_email_is_refused_by_the_database(engine: AsyncEngine) -> None:
    email = f"dup.{uuid4().hex}@example.test"
    await _insert_user(engine, email)

    with pytest.raises(IntegrityError, match="uq_users_email"):
        await _insert_user(engine, email)


async def test_audit_entries_cannot_be_updated(engine: AsyncEngine) -> None:
    actor = await _insert_user(engine, f"audit.{uuid4().hex}@example.test")
    entry_id = await _insert_audit(engine, actor)

    with pytest.raises(DBAPIError, match="append-only"):
        async with engine.begin() as connection:
            await connection.execute(
                text("UPDATE audit_log_entries SET action = 'tampered' WHERE entry_id = :id"),
                {"id": entry_id},
            )


async def test_audit_entries_cannot_be_deleted(engine: AsyncEngine) -> None:
    actor = await _insert_user(engine, f"audit.{uuid4().hex}@example.test")
    entry_id = await _insert_audit(engine, actor)

    with pytest.raises(DBAPIError, match="append-only"):
        async with engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM audit_log_entries WHERE entry_id = :id"), {"id": entry_id}
            )


async def test_user_with_audit_history_cannot_be_deleted(engine: AsyncEngine) -> None:
    actor = await _insert_user(engine, f"audit.{uuid4().hex}@example.test")
    await _insert_audit(engine, actor)

    with pytest.raises(IntegrityError, match="fk_audit_log_entries_actor_id_users"):
        async with engine.begin() as connection:
            await connection.execute(text("DELETE FROM users WHERE user_id = :id"), {"id": actor})
