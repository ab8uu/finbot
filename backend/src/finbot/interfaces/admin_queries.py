from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID

from finbot.domain.enums import UserRole


@dataclass(frozen=True, slots=True)
class PlatformCounts:
    users_by_role: Mapping[str, int]
    users_verified: int
    users_consented: int
    users_locked: int
    users_suspended: int
    documents_by_status: Mapping[str, int]
    imports_by_status: Mapping[str, int]
    runs_by_status: Mapping[str, int]
    findings_by_status: Mapping[str, int]
    questions_by_outcome: Mapping[str, int]
    calculations_by_outcome: Mapping[str, int]
    conversations: int
    jobs_by_status: Mapping[str, int]


@dataclass(frozen=True, slots=True)
class DailyActivity:
    day: date
    registrations: int
    documents: int
    questions: int
    calculations: int


@dataclass(frozen=True, slots=True)
class UserRow:
    user_id: UUID
    full_name: str
    email: str
    role: UserRole
    created_at: datetime
    email_verified: bool
    consent_granted_at: datetime | None
    locked_until: datetime | None
    suspended_at: datetime | None
    documents: int
    questions: int
    last_seen_at: datetime | None


class InsightArea(StrEnum):
    ACCOUNTS = "accounts"
    QUESTIONS = "questions"
    DOCUMENTS = "documents"
    RECONCILIATIONS = "reconciliations"


@dataclass(frozen=True, slots=True)
class InsightTile:
    label: str
    value: str
    note: str = ""


@dataclass(frozen=True, slots=True)
class InsightBreakdown:
    title: str
    counts: Mapping[str, int]


@dataclass(frozen=True, slots=True)
class Insight:
    tiles: Sequence[InsightTile]
    breakdowns: Sequence[InsightBreakdown]
    daily_label: str
    daily: Sequence[tuple[date, int]]
    columns: Sequence[str]
    rows: Sequence[Sequence[str]]


class AccountState(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    LOCKED = "locked"
    UNVERIFIED = "unverified"
    NO_CONSENT = "no_consent"


class UserSort(StrEnum):
    NEWEST = "newest"
    OLDEST = "oldest"
    NAME = "name"
    LAST_SEEN = "last_seen"


@dataclass(frozen=True, slots=True)
class UserFilter:
    search: str = ""
    role: UserRole | None = None
    state: AccountState | None = None
    sort: UserSort = UserSort.NEWEST


@dataclass(frozen=True, slots=True)
class UserPage:
    rows: Sequence[UserRow]
    total: int


@dataclass(frozen=True, slots=True)
class AuditRow:
    entry_id: UUID
    occurred_at: datetime
    action: str
    actor_id: UUID | None
    actor_email: str | None
    details: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class EscalationRow:
    kind: str
    subject_id: UUID
    user_id: UUID
    user_email: str
    occurred_at: datetime
    reason: str
    summary: str


class IAdminQueries(Protocol):
    async def counts(self) -> PlatformCounts: ...

    async def daily_activity(self, since: date) -> Sequence[DailyActivity]: ...

    async def users(
        self, query: UserFilter, *, now: datetime, limit: int, offset: int
    ) -> UserPage: ...

    async def audit(
        self, *, action_prefix: str, actor_id: UUID | None, limit: int
    ) -> Sequence[AuditRow]: ...

    async def insight(self, area: InsightArea, *, since: date, now: datetime) -> Insight: ...

    async def escalations(self, *, limit: int) -> Sequence[EscalationRow]: ...


class ISpendLedger(Protocol):
    def spent_and_budget(self) -> tuple[float, float]: ...

    def by_purpose(self) -> Mapping[str, float]: ...

    def by_day(self, since: date) -> Mapping[date, float]: ...
