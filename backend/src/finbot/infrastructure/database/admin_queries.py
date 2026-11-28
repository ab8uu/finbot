"""IAdminQueries over PostgreSQL: the admin dashboard's counts and lists.

Each read opens its own short session and only reads. Counts are grouped in
the database, so the dashboard costs a handful of queries however many rows
there are.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import Select, and_, cast, func, not_, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import InstrumentedAttribute
from sqlalchemy.sql.sqltypes import Date

from finbot.domain.enums import QueryOutcome, ResolutionStatus
from finbot.infrastructure.database.admin_insights import build_insight
from finbot.infrastructure.database.tables import (
    audit_log_entry,
    document,
    job,
    reconciliation,
    tax,
    transaction,
    user,
)
from finbot.interfaces.admin_queries import (
    AccountState,
    AuditRow,
    DailyActivity,
    EscalationRow,
    Insight,
    InsightArea,
    PlatformCounts,
    UserFilter,
    UserPage,
    UserRow,
    UserSort,
)

# Questions FinBot did not answer, so a person may need to look at them.
_UNANSWERED = (QueryOutcome.OUT_OF_SCOPE, QueryOutcome.ESCALATED_UNSUPPORTED)
_SUMMARY_LENGTH = 160


class SqlAdminQueries:
    """Read-only; one instance serves every request."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Sessions come from the composition root's factory."""
        self._sessions = session_factory

    async def counts(self) -> PlatformCounts:
        """Every count the overview shows."""
        users = user.User
        now = datetime.now(UTC)
        async with self._sessions() as session:

            async def grouped(column: InstrumentedAttribute[Any]) -> dict[str, int]:
                rows = await session.execute(select(column, func.count()).group_by(column))
                return {_label(key): int(count) for key, count in rows.all()}

            async def scalar(statement: Select[Any]) -> int:
                return int((await session.execute(statement)).scalar_one())

            return PlatformCounts(
                users_by_role=await grouped(users.role),
                users_verified=await scalar(
                    select(func.count()).where(users.email_verified_at.is_not(None))
                ),
                users_consented=await scalar(
                    select(func.count()).where(users.consent_granted_at.is_not(None))
                ),
                users_locked=await scalar(select(func.count()).where(users.locked_until > now)),
                users_suspended=await scalar(
                    select(func.count()).where(users.suspended_at.is_not(None))
                ),
                documents_by_status=await grouped(document.FinancialDocument.status),
                imports_by_status=await grouped(transaction.TransactionImport.status),
                runs_by_status=await grouped(reconciliation.ReconciliationRun.status),
                findings_by_status=await grouped(
                    reconciliation.DiscrepancyFinding.resolution_status
                ),
                questions_by_outcome=await grouped(tax.TaxQuery.outcome),
                calculations_by_outcome=await grouped(tax.TaxCalculation.outcome),
                conversations=await scalar(select(func.count()).select_from(tax.Conversation)),
                jobs_by_status=await grouped(job.Job.status),
            )

    async def daily_activity(self, since: date) -> Sequence[DailyActivity]:
        """One row per day from ``since`` to today, zero-filled."""
        start = datetime.combine(since, time.min, tzinfo=UTC)
        async with self._sessions() as session:

            async def per_day(column: InstrumentedAttribute[datetime]) -> Mapping[date, int]:
                day = cast(column, Date)
                rows = await session.execute(
                    select(day, func.count()).where(column >= start).group_by(day)
                )
                return {key: int(count) for key, count in rows.all()}

            registrations = await per_day(user.User.created_at)
            documents = await per_day(document.FinancialDocument.uploaded_at)
            questions = await per_day(tax.TaxQuery.asked_at)
            calculations = await per_day(tax.TaxCalculation.requested_at)
        days = (datetime.now(UTC).date() - since).days + 1
        return [
            DailyActivity(
                day,
                registrations.get(day, 0),
                documents.get(day, 0),
                questions.get(day, 0),
                calculations.get(day, 0),
            )
            for day in (since + timedelta(days=offset) for offset in range(max(days, 0)))
        ]

    async def users(self, query: UserFilter, *, now: datetime, limit: int, offset: int) -> UserPage:
        """Accounts matching ``query``; ``now`` decides who is locked out."""
        users = user.User
        documents = (
            select(func.count())
            .where(document.FinancialDocument.user_id == users.user_id)
            .scalar_subquery()
        )
        questions = (
            select(func.count()).where(tax.TaxQuery.user_id == users.user_id).scalar_subquery()
        )
        last_seen = (
            select(func.max(audit_log_entry.AuditLogEntry.timestamp))
            .where(audit_log_entry.AuditLogEntry.actor_id == users.user_id)
            .scalar_subquery()
        )
        conditions: list[Any] = []
        needle = query.search.strip()
        if needle:
            # % and _ typed by the admin are searched for, not treated as wildcards.
            escaped = needle.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")
            pattern = f"%{escaped}%"
            conditions.append(
                or_(
                    users.email.ilike(pattern, escape="\\"),
                    users.full_name.ilike(pattern, escape="\\"),
                )
            )
        if query.role is not None:
            conditions.append(users.role == query.role)
        locked = and_(users.locked_until.is_not(None), users.locked_until > now)
        match query.state:
            case AccountState.ACTIVE:
                conditions += [users.suspended_at.is_(None), not_(locked)]
            case AccountState.SUSPENDED:
                conditions.append(users.suspended_at.is_not(None))
            case AccountState.LOCKED:
                conditions.append(locked)
            case AccountState.UNVERIFIED:
                conditions.append(users.email_verified_at.is_(None))
            case AccountState.NO_CONSENT:
                conditions.append(users.consent_granted_at.is_(None))
            case None:
                pass
        condition = and_(true(), *conditions)
        order = {
            UserSort.NEWEST: [users.created_at.desc()],
            UserSort.OLDEST: [users.created_at.asc()],
            UserSort.NAME: [func.lower(users.full_name).asc(), users.created_at.desc()],
            UserSort.LAST_SEEN: [last_seen.desc().nulls_last(), users.created_at.desc()],
        }[query.sort]
        async with self._sessions() as session:
            total = int(
                (
                    await session.execute(select(func.count()).select_from(users).where(condition))
                ).scalar_one()
            )
            rows = await session.execute(
                select(users, documents, questions, last_seen)
                .where(condition)
                .order_by(*order)
                .limit(limit)
                .offset(offset)
            )
            found = [
                UserRow(
                    user_id=row.user_id,
                    full_name=row.full_name,
                    email=row.email,
                    role=row.role,
                    created_at=row.created_at,
                    email_verified=row.email_verified_at is not None,
                    consent_granted_at=row.consent_granted_at,
                    locked_until=row.locked_until,
                    suspended_at=row.suspended_at,
                    documents=int(docs),
                    questions=int(asked),
                    last_seen_at=seen,
                )
                for row, docs, asked, seen in rows.all()
            ]
        return UserPage(found, total)

    async def insight(self, area: InsightArea, *, since: date, now: datetime) -> Insight:
        """The detailed page for one of the overview's tiles."""
        async with self._sessions() as session:
            return await build_insight(session, area, since=since, now=now)

    async def audit(
        self, *, action_prefix: str, actor_id: UUID | None, limit: int
    ) -> Sequence[AuditRow]:
        """The newest audit entries, optionally of one kind or by one actor."""
        entries = audit_log_entry.AuditLogEntry
        statement = (
            select(entries, user.User.email)
            .join(user.User, user.User.user_id == entries.actor_id, isouter=True)
            .order_by(entries.timestamp.desc())
            .limit(limit)
        )
        if action_prefix:
            statement = statement.where(entries.action.startswith(action_prefix))
        if actor_id is not None:
            statement = statement.where(entries.actor_id == actor_id)
        async with self._sessions() as session:
            rows = await session.execute(statement)
            return [
                AuditRow(
                    entry_id=entry.entry_id,
                    occurred_at=entry.timestamp,
                    action=entry.action,
                    actor_id=entry.actor_id,
                    actor_email=email,
                    details=dict(entry.details),
                )
                for entry, email in rows.all()
            ]

    async def escalations(self, *, limit: int) -> Sequence[EscalationRow]:
        """Questions FinBot could not answer and findings users escalated, newest first."""
        queries, users = tax.TaxQuery, user.User
        findings, runs = reconciliation.DiscrepancyFinding, reconciliation.ReconciliationRun
        async with self._sessions() as session:
            asked = await session.execute(
                select(queries, users.email)
                .join(users, users.user_id == queries.user_id)
                .where(queries.outcome.in_(_UNANSWERED))
                .order_by(queries.asked_at.desc())
                .limit(limit)
            )
            escalated = await session.execute(
                select(findings, runs.user_id, users.email)
                .join(runs, runs.run_id == findings.run_id)
                .join(users, users.user_id == runs.user_id)
                .where(findings.resolution_status == ResolutionStatus.ESCALATED)
                .order_by(findings.decided_at.desc().nulls_last())
                .limit(limit)
            )
            rows = [
                EscalationRow(
                    kind="question",
                    subject_id=query.query_id,
                    user_id=query.user_id,
                    user_email=email,
                    occurred_at=query.asked_at,
                    reason=_reason(query.escalation_payload, query.outcome),
                    summary=_short(query.question_text or "(question text cleared)"),
                )
                for query, email in asked.all()
            ] + [
                EscalationRow(
                    kind="finding",
                    subject_id=finding.finding_id,
                    user_id=owner,
                    user_email=email,
                    occurred_at=finding.decided_at or finding.created_at,
                    reason=finding.finding_type.value,
                    summary=_short(finding.description or "(explanation cleared)"),
                )
                for finding, owner, email in escalated.all()
            ]
        rows.sort(key=lambda row: row.occurred_at, reverse=True)
        return rows[:limit]


def _label(key: object) -> str:
    if key is None:
        return "PENDING"
    return str(getattr(key, "value", key))


def _reason(payload: Mapping[str, Any] | None, outcome: object) -> str:
    reason = (payload or {}).get("reason")
    return str(reason) if reason else _label(outcome).lower()


def _short(text: str) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= _SUMMARY_LENGTH else f"{flat[:_SUMMARY_LENGTH].rstrip()}…"
