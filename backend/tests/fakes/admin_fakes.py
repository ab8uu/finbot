"""In-memory IAdminQueries and ISpendLedger for the admin router's tests.

They read the harness's committed state, so a test that registers users and
asks questions sees them on the dashboard, as the SQL implementation would.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime, timedelta
from uuid import UUID

from finbot.domain.enums import QueryOutcome
from finbot.domain.models.user import User
from finbot.interfaces.admin_queries import (
    AccountState,
    AuditRow,
    DailyActivity,
    EscalationRow,
    Insight,
    InsightArea,
    InsightBreakdown,
    InsightTile,
    PlatformCounts,
    UserFilter,
    UserPage,
    UserRow,
    UserSort,
)
from tests.fakes.in_memory_unit_of_work import InMemoryStore


def _counted(values: Sequence[object]) -> dict[str, int]:
    return {str(getattr(v, "value", v) or "PENDING"): n for v, n in Counter(values).items()}


class InMemoryAdminQueries:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    async def counts(self) -> PlatformCounts:
        state = self._store.state
        users = list(state.users.values())
        return PlatformCounts(
            users_by_role=_counted([u.role for u in users]),
            users_verified=sum(u.is_email_verified for u in users),
            users_consented=sum(u.has_consent for u in users),
            users_locked=sum(u.locked_until is not None for u in users),
            users_suspended=sum(u.is_suspended for u in users),
            documents_by_status=_counted([d.status for d in state.documents.values()]),
            imports_by_status=_counted([i.status for i in state.reconciliation.imports.values()]),
            runs_by_status=_counted([r.status for r in state.reconciliation.runs.values()]),
            findings_by_status=_counted(
                [f.resolution_status for f in state.reconciliation.findings.values()]
            ),
            questions_by_outcome=_counted([q.outcome for q in state.tax.queries.values()]),
            calculations_by_outcome=_counted([c.outcome for c in state.tax.calculations.values()]),
            conversations=len(state.tax.conversations),
            jobs_by_status=_counted([j.status for j in state.jobs.values()]),
        )

    async def daily_activity(self, since: date) -> Sequence[DailyActivity]:
        return [DailyActivity(since + timedelta(days=i), 0, 0, 0, 0) for i in range(3)]

    async def users(self, query: UserFilter, *, now: datetime, limit: int, offset: int) -> UserPage:
        state = self._store.state
        needle = query.search.strip().lower()

        def locked(u: User) -> bool:
            return u.locked_until is not None and u.locked_until > now

        states: dict[AccountState | None, Callable[[User], bool]] = {
            None: lambda _u: True,
            AccountState.ACTIVE: lambda u: u.suspended_at is None and not locked(u),
            AccountState.SUSPENDED: lambda u: u.suspended_at is not None,
            AccountState.LOCKED: locked,
            AccountState.UNVERIFIED: lambda u: not u.is_email_verified,
            AccountState.NO_CONSENT: lambda u: u.consent_granted_at is None,
        }
        in_state = states[query.state]
        matching = [
            u
            for u in state.users.values()
            if (not needle or needle in u.email.lower() or needle in u.full_name.lower())
            and (query.role is None or u.role is query.role)
            and in_state(u)
        ]
        if query.sort is UserSort.NAME:
            matching.sort(key=lambda u: u.full_name.lower())
        else:
            matching.sort(key=lambda u: u.created_at, reverse=query.sort is not UserSort.OLDEST)
        rows = [
            UserRow(
                user_id=u.user_id,
                full_name=u.full_name,
                email=u.email,
                role=u.role,
                created_at=u.created_at,
                email_verified=u.is_email_verified,
                consent_granted_at=u.consent_granted_at,
                locked_until=u.locked_until,
                suspended_at=u.suspended_at,
                documents=sum(d.user_id == u.user_id for d in state.documents.values()),
                questions=sum(q.user_id == u.user_id for q in state.tax.queries.values()),
                last_seen_at=None,
            )
            for u in matching[offset : offset + limit]
        ]
        return UserPage(rows, len(matching))

    async def insight(self, area: InsightArea, *, since: date, now: datetime) -> Insight:
        state = self._store.state
        del now
        return Insight(
            tiles=[InsightTile(area.value.title(), str(len(state.users)))],
            breakdowns=[
                InsightBreakdown("By role", Counter(u.role.value for u in state.users.values()))
            ],
            daily_label="Per day",
            daily=[(since, 0)],
            columns=["Email"],
            rows=[[u.email] for u in state.users.values()],
        )

    async def audit(
        self, *, action_prefix: str, actor_id: UUID | None, limit: int
    ) -> Sequence[AuditRow]:
        state = self._store.state
        emails = {u.user_id: u.email for u in state.users.values()}
        entries = [
            e
            for e in reversed(state.audit)
            if e.action.value.startswith(action_prefix)
            and (actor_id is None or e.actor_id == actor_id)
        ]
        return [
            AuditRow(
                entry_id=UUID(int=index),
                occurred_at=e.occurred_at,
                action=e.action.value,
                actor_id=e.actor_id,
                actor_email=emails.get(e.actor_id) if e.actor_id else None,
                details=dict(e.details),
            )
            for index, e in enumerate(entries[:limit])
        ]

    async def escalations(self, *, limit: int) -> Sequence[EscalationRow]:
        state = self._store.state
        emails = {u.user_id: u.email for u in state.users.values()}
        unanswered = (QueryOutcome.OUT_OF_SCOPE, QueryOutcome.ESCALATED_UNSUPPORTED)
        return [
            EscalationRow(
                kind="question",
                subject_id=q.query_id,
                user_id=q.user_id,
                user_email=emails.get(q.user_id, ""),
                occurred_at=q.asked_at,
                reason=str((q.escalation_payload or {}).get("reason", "")),
                summary=q.question_text or "",
            )
            for q in state.tax.queries.values()
            if q.outcome in unanswered
        ][:limit]


class FakeSpendLedger:
    def spent_and_budget(self) -> tuple[float, float]:
        return 1.25, 18.0

    def by_purpose(self) -> Mapping[str, float]:
        return {"app": 1.0, "evaluation": 0.25}

    def by_day(self, since: date) -> Mapping[date, float]:
        return {since: 0.5}
