from __future__ import annotations

import asyncio

import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from finbot.security.password_hasher import BcryptPasswordHasher
from tests.integration.database.conftest import alembic_config

pytestmark = pytest.mark.integration

ADMIN_EMAIL = "Platform.Admin@Example.test"
ADMIN_PASSWORD = "Seeded-Admin-Pass-2026"


async def _reseed(database_url: str, monkeypatch: pytest.MonkeyPatch, password: str) -> None:
    monkeypatch.setenv("FINBOT_ADMIN_EMAIL", ADMIN_EMAIL)
    monkeypatch.setenv("FINBOT_ADMIN_PASSWORD", password)
    monkeypatch.setenv("FINBOT_PASSWORD_HASH_ROUNDS", "4")
    config = alembic_config(database_url)
    # Alembic's env.py runs its own event loop, so it cannot share the test's loop.
    await asyncio.to_thread(command.downgrade, config, "0001_accounts")
    await asyncio.to_thread(command.upgrade, config, "head")


async def _admin_rows(engine: AsyncEngine) -> list[tuple[str, str, bool]]:
    async with engine.connect() as connection:
        rows = await connection.execute(
            text(
                "SELECT role::text, password_hash, email_verified_at IS NOT NULL"
                " FROM users WHERE email = :email"
            ),
            {"email": ADMIN_EMAIL.lower()},
        )
        return [(row[0], row[1], row[2]) for row in rows]


async def test_seed_creates_one_verified_platform_admin(
    migrated_database_url: str, engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _reseed(migrated_database_url, monkeypatch, ADMIN_PASSWORD)

    rows = await _admin_rows(engine)

    assert [(role, verified) for role, _, verified in rows] == [("PLATFORM_ADMIN", True)]


async def test_seeded_admin_password_verifies(
    migrated_database_url: str, engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _reseed(migrated_database_url, monkeypatch, ADMIN_PASSWORD)

    (_, password_hash, _), *_ = await _admin_rows(engine)

    assert BcryptPasswordHasher(rounds=4).verify(ADMIN_PASSWORD, password_hash)


async def test_reseeding_never_duplicates_or_resets_the_admin(
    migrated_database_url: str, engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _reseed(migrated_database_url, monkeypatch, ADMIN_PASSWORD)
    (_, first_hash, _), *_ = await _admin_rows(engine)

    await _reseed(migrated_database_url, monkeypatch, "A-Different-Pass-9999")
    rows = await _admin_rows(engine)

    assert [password_hash for _, password_hash, _ in rows] == [first_hash]


def test_weak_admin_password_fails_the_migration(
    migrated_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FINBOT_ADMIN_EMAIL", "weak.admin@example.test")
    monkeypatch.setenv("FINBOT_ADMIN_PASSWORD", "short")
    config = alembic_config(migrated_database_url)
    command.downgrade(config, "0001_accounts")

    with pytest.raises(ValueError, match="password policy"):
        command.upgrade(config, "head")

    monkeypatch.delenv("FINBOT_ADMIN_EMAIL")
    command.upgrade(config, "head")
