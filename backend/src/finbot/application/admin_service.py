from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID

from finbot.domain.enums import AuditAction, UserRole
from finbot.domain.exceptions import FieldValidationError, PermissionDeniedError, UserNotFoundError
from finbot.domain.models.audit import AuditDetailValue, AuditEntry
from finbot.domain.models.knowledge_base import KnowledgeBaseVersion
from finbot.domain.models.user import User
from finbot.interfaces.admin_queries import (
    AuditRow,
    DailyActivity,
    EscalationRow,
    IAdminQueries,
    Insight,
    InsightArea,
    ISpendLedger,
    PlatformCounts,
    UserFilter,
    UserPage,
)
from finbot.interfaces.clock import IClock
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork, UnitOfWorkFactory
from finbot.services.reasoning.rule_registry import RuleRegistry

ACTIVITY_DAYS = 30
MAX_PAGE = 100
SELF = "self"


@dataclass(frozen=True, slots=True)
class RuleStatus:
    rule_id: str
    version: str
    tax_year: int
    active: bool
    failing_case: str | None


@dataclass(frozen=True, slots=True)
class Spend:
    spent_usd: float
    budget_usd: float
    by_purpose: Mapping[str, float]
    by_day: Mapping[date, float]


@dataclass(frozen=True, slots=True)
class Overview:
    counts: PlatformCounts
    activity: Sequence[DailyActivity]
    knowledge_base: KnowledgeBaseVersion | None
    rules: Sequence[RuleStatus]
    spend: Spend


class AdminService:
    def __init__(
        self,
        *,
        unit_of_work: UnitOfWorkFactory,
        queries: IAdminQueries,
        spend: ISpendLedger,
        rules: RuleRegistry,
        clock: IClock,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._queries = queries
        self._spend = spend
        self._rules = rules
        self._clock = clock

    async def overview(self, admin: User) -> Overview:
        _require_admin(admin)
        since = self._clock.now().date() - timedelta(days=ACTIVITY_DAYS - 1)
        async with self._unit_of_work() as unit:
            knowledge_base = await unit.knowledge_base.active_version()
        spent, budget = self._spend.spent_and_budget()
        return Overview(
            counts=await self._queries.counts(),
            activity=await self._queries.daily_activity(since),
            knowledge_base=knowledge_base,
            rules=self._rule_status(),
            spend=Spend(spent, budget, self._spend.by_purpose(), self._spend.by_day(since)),
        )

    async def users(self, admin: User, query: UserFilter, *, limit: int, offset: int) -> UserPage:
        _require_admin(admin)
        return await self._queries.users(
            query,
            now=self._clock.now(),
            limit=min(max(limit, 1), MAX_PAGE),
            offset=max(offset, 0),
        )

    async def audit(
        self, admin: User, *, action_prefix: str, actor_id: UUID | None, limit: int
    ) -> Sequence[AuditRow]:
        _require_admin(admin)
        return await self._queries.audit(
            action_prefix=action_prefix, actor_id=actor_id, limit=min(max(limit, 1), MAX_PAGE)
        )

    async def insight(self, admin: User, area: InsightArea) -> Insight:
        _require_admin(admin)
        now = self._clock.now()
        since = now.date() - timedelta(days=ACTIVITY_DAYS - 1)
        return await self._queries.insight(area, since=since, now=now)

    async def escalations(self, admin: User, *, limit: int) -> Sequence[EscalationRow]:
        _require_admin(admin)
        return await self._queries.escalations(limit=min(max(limit, 1), MAX_PAGE))

    async def suspend(self, admin: User, user_id: UUID) -> User:
        _require_admin(admin)
        _not_self(admin, user_id)
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            target = await _target(unit, user_id)
            if target.is_suspended:
                return target
            updated = target.suspended(now)
            await unit.users.save(updated)
            ended = await unit.sessions.revoke_all_for_user(user_id, now)
            await self._audit(unit, admin, AuditAction.ADMIN_USER_SUSPENDED, user_id, ended)
            await unit.commit()
        return updated

    async def reinstate(self, admin: User, user_id: UUID) -> User:
        _require_admin(admin)
        async with self._unit_of_work() as unit:
            target = await _target(unit, user_id)
            if not target.is_suspended:
                return target
            updated = target.reinstated()
            await unit.users.save(updated)
            await self._audit(unit, admin, AuditAction.ADMIN_USER_REINSTATED, user_id)
            await unit.commit()
        return updated

    async def unlock(self, admin: User, user_id: UUID) -> User:
        _require_admin(admin)
        async with self._unit_of_work() as unit:
            target = await _target(unit, user_id)
            updated = target.unlocked()
            await unit.users.save(updated)
            await self._audit(unit, admin, AuditAction.ADMIN_USER_UNLOCKED, user_id)
            await unit.commit()
        return updated

    async def sign_out(self, admin: User, user_id: UUID) -> int:
        _require_admin(admin)
        _not_self(admin, user_id)
        now = self._clock.now()
        async with self._unit_of_work() as unit:
            await _target(unit, user_id)
            ended = await unit.sessions.revoke_all_for_user(user_id, now)
            await self._audit(unit, admin, AuditAction.ADMIN_USER_SIGNED_OUT, user_id, ended)
            await unit.commit()
        return ended

    async def set_role(self, admin: User, user_id: UUID, role: UserRole) -> User:
        _require_admin(admin)
        _not_self(admin, user_id)
        async with self._unit_of_work() as unit:
            target = await _target(unit, user_id)
            if target.role is role:
                return target
            updated = target.with_role(role)
            await unit.users.save(updated)
            await unit.audit.record(
                AuditEntry(
                    AuditAction.ADMIN_ROLE_CHANGED,
                    self._clock.now(),
                    admin.user_id,
                    {"user_id": str(user_id), "from": target.role.value, "to": role.value},
                )
            )
            await unit.commit()
        return updated

    def _rule_status(self) -> list[RuleStatus]:
        rows = [
            RuleStatus(rule.rule_id, rule.version, rule.tax_year, True, None)
            for rule in self._rules.active
        ] + [
            RuleStatus(
                blocked.rule.rule_id,
                blocked.rule.version,
                blocked.rule.tax_year,
                False,
                blocked.case.working,
            )
            for blocked in self._rules.blocked
        ]
        return sorted(rows, key=lambda row: (row.rule_id, row.tax_year))

    async def _audit(
        self,
        unit: IUnitOfWork,
        admin: User,
        action: AuditAction,
        user_id: UUID,
        sessions_ended: int | None = None,
    ) -> None:
        details: dict[str, AuditDetailValue] = {"user_id": str(user_id)}
        if sessions_ended is not None:
            details["sessions_ended"] = sessions_ended
        await unit.audit.record(AuditEntry(action, self._clock.now(), admin.user_id, details))


def _require_admin(user: User) -> None:
    if user.role is not UserRole.PLATFORM_ADMIN or user.is_suspended:
        raise PermissionDeniedError("the admin dashboard is for Platform Admins")


def _not_self(admin: User, user_id: UUID) -> None:
    if admin.user_id == user_id:
        raise FieldValidationError("user_id", [SELF])


async def _target(unit: IUnitOfWork, user_id: UUID) -> User:
    target = await unit.users.get(user_id, for_update=True)
    if target is None:
        raise UserNotFoundError("no such account")
    return target
