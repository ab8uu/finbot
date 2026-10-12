from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from finbot.domain.enums import AuditAction, EmailTokenPurpose, UserRole
from finbot.domain.exceptions import ServiceUnavailableError
from finbot.domain.models.audit import AuditEntry
from finbot.domain.models.credentials import EmailToken, RefreshSession
from finbot.domain.models.user import User
from finbot.infrastructure.database.session import build_engine, build_session_factory
from finbot.infrastructure.database.tables.audit_log_entry import AuditLogEntry
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork

pytestmark = pytest.mark.integration

NOW = datetime(2026, 10, 12, 9, 0, tzinfo=UTC)
UNREACHABLE_DATABASE_URL = "postgresql+asyncpg://nobody:nothing@127.0.0.1:1/none"

SessionFactory = async_sessionmaker[AsyncSession]


def _new_user() -> User:
    return User(
        user_id=uuid4(),
        full_name="Repository Test",
        email=f"repo.{uuid4().hex}@example.test",
        password_hash="$2b$04$hash",
        role=UserRole.CITIZEN,
        created_at=NOW,
    )


async def _persist(session_factory: SessionFactory, user: User) -> None:
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.users.add(user)
        await unit.commit()


async def test_user_round_trips_through_the_database(session_factory: SessionFactory) -> None:
    user = _new_user()
    await _persist(session_factory, user)

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        loaded = await unit.users.get_by_email(user.email)

    assert loaded is not None
    assert (loaded.user_id, loaded.role, loaded.failed_login_count) == (
        user.user_id,
        UserRole.CITIZEN,
        0,
    )


async def test_saved_user_changes_are_persisted(session_factory: SessionFactory) -> None:
    user = _new_user()
    await _persist(session_factory, user)
    changed = replace(user, full_name="Renamed", consent_granted_at=NOW, failed_login_count=2)

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.users.save(changed)
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        loaded = await unit.users.get(user.user_id, for_update=True)

    assert loaded is not None
    assert (loaded.full_name, loaded.consent_granted_at, loaded.failed_login_count) == (
        "Renamed",
        NOW,
        2,
    )


async def test_uncommitted_unit_of_work_leaves_nothing_behind(
    session_factory: SessionFactory,
) -> None:
    user = _new_user()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.users.add(user)

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        assert await unit.users.get(user.user_id) is None


async def _write_then_fail(session_factory: SessionFactory, user: User) -> None:
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.users.add(user)
        await unit.audit.record(AuditEntry(AuditAction.ACCOUNT_REGISTERED, NOW, user.user_id))
        raise RuntimeError("simulated failure after both writes")


async def test_exception_inside_unit_of_work_rolls_back_every_write(
    session_factory: SessionFactory,
) -> None:
    user = _new_user()

    with pytest.raises(RuntimeError):
        await _write_then_fail(session_factory, user)

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        assert await unit.users.get(user.user_id) is None


async def test_duplicate_email_fails_the_unit_of_work(session_factory: SessionFactory) -> None:
    user = _new_user()
    await _persist(session_factory, user)

    with pytest.raises(IntegrityError):
        await _persist(session_factory, replace(user, user_id=uuid4()))


async def test_unreachable_database_raises_service_unavailable() -> None:
    engine = build_engine(UNREACHABLE_DATABASE_URL)
    try:
        with pytest.raises(ServiceUnavailableError):
            async with SqlAlchemyUnitOfWork(build_session_factory(engine)) as unit:
                await unit.users.get(uuid4())
    finally:
        await engine.dispose()


async def test_revoke_all_sessions_ends_only_active_ones(session_factory: SessionFactory) -> None:
    user = _new_user()
    await _persist(session_factory, user)
    sessions = [
        RefreshSession(uuid4(), user.user_id, uuid4().hex * 2, NOW, NOW + timedelta(days=7))
        for _ in range(3)
    ]
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        for session in sessions:
            await unit.sessions.add(session)
        await unit.sessions.revoke(sessions[0].token_id, NOW)
        ended = await unit.sessions.revoke_all_for_user(user.user_id, NOW)
        await unit.commit()

    assert ended == 2


async def test_session_is_found_by_hash(session_factory: SessionFactory) -> None:
    user = _new_user()
    await _persist(session_factory, user)
    session = RefreshSession(uuid4(), user.user_id, uuid4().hex * 2, NOW, NOW + timedelta(days=7))

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.sessions.add(session)
        found = await unit.sessions.get_by_hash(session.token_hash, for_update=True)

    assert found == session


async def test_consume_unused_tokens_retires_only_that_purpose(
    session_factory: SessionFactory,
) -> None:
    user = _new_user()
    await _persist(session_factory, user)
    later = NOW + timedelta(hours=1)
    verify = EmailToken(uuid4(), user.user_id, EmailTokenPurpose.VERIFY, uuid4().hex * 2, later)
    reset = EmailToken(uuid4(), user.user_id, EmailTokenPurpose.RESET, uuid4().hex * 2, later)

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.email_tokens.add(verify)
        await unit.email_tokens.add(reset)
        retired = await unit.email_tokens.consume_unused_for_user(
            user.user_id, EmailTokenPurpose.VERIFY, NOW
        )
        still_usable = await unit.email_tokens.get_by_hash(reset.token_hash)

    assert (retired, still_usable is not None and still_usable.is_usable(NOW)) == (1, True)


async def test_audit_entry_is_written_with_its_details(session_factory: SessionFactory) -> None:
    user = _new_user()
    await _persist(session_factory, user)
    entry = AuditEntry(AuditAction.CONSENT_GRANTED, NOW, user.user_id, {"source": "test"})

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.audit.record(entry)
        await unit.commit()
    async with session_factory() as session:
        count = await session.scalar(
            select(func.count())
            .select_from(AuditLogEntry)
            .where(
                AuditLogEntry.actor_id == user.user_id,
                AuditLogEntry.details["source"].astext == "test",
            )
        )

    assert count == 1
