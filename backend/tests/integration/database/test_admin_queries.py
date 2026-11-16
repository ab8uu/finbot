"""The admin dashboard's queries against real PostgreSQL."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from finbot.domain.enums import AuditAction, UserRole
from finbot.domain.models.audit import AuditEntry
from finbot.domain.models.user import User
from finbot.infrastructure.database.admin_queries import SqlAdminQueries
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork

pytestmark = pytest.mark.integration

SessionFactory = async_sessionmaker[AsyncSession]


async def test_users_counts_and_audit_are_read_across_the_platform(
    session_factory: SessionFactory,
) -> None:
    now = datetime.now(UTC)
    tag = uuid4().hex
    suspended = User(
        uuid4(), "Sana Admin-Test", f"sana.{tag}@example.test", "$2b$04$h", UserRole.CITIZEN, now
    ).suspended(now)
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.users.add(suspended)
        await unit.audit.record(
            AuditEntry(AuditAction.ADMIN_USER_SUSPENDED, now, suspended.user_id, {"user_id": "x"})
        )
        await unit.commit()
    queries = SqlAdminQueries(session_factory)

    counts = await queries.counts()
    page = await queries.users(search=tag, limit=10, offset=0)
    audit = await queries.audit(action_prefix="admin.", actor_id=suspended.user_id, limit=5)
    activity = await queries.daily_activity(now.date() - timedelta(days=2))

    assert counts.users_suspended >= 1
    assert counts.users_by_role.get("CITIZEN", 0) >= 1
    assert page.total == 1
    (row,) = page.rows
    assert (row.email, row.suspended_at is not None, row.documents, row.questions) == (
        suspended.email,
        True,
        0,
        0,
    )
    assert row.last_seen_at is not None
    assert [(a.action, a.actor_email) for a in audit] == [("admin.user_suspended", suspended.email)]
    assert [day.day for day in activity][-1] == now.date()
    assert activity[-1].registrations >= 1
    assert isinstance(await queries.escalations(limit=5), list)
