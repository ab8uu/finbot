"""Read models for the admin dashboard: platform-wide counts and lists.

Everything else in FinBot reads one user's own records. The dashboard reads
across users, so its queries live behind their own port: aggregates and lists
built for display, never handed to a service that acts on a user's data.
Audit details carry identifiers and reason codes only, never personal data.
"""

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
    """How much of everything there is, by state."""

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
    """New accounts, documents, questions and calculations on one day."""

    day: date
    registrations: int
    documents: int
    questions: int
    calculations: int


@dataclass(frozen=True, slots=True)
class UserRow:
    """One account as the admin's user list shows it."""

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
    """The overview's four tiles, each with its own detailed page."""

    ACCOUNTS = "accounts"
    QUESTIONS = "questions"
    DOCUMENTS = "documents"
    RECONCILIATIONS = "reconciliations"


@dataclass(frozen=True, slots=True)
class InsightTile:
    """One headline number."""

    label: str
    value: str
    note: str = ""


@dataclass(frozen=True, slots=True)
class InsightBreakdown:
    """Counts by one property, largest first."""

    title: str
    counts: Mapping[str, int]


@dataclass(frozen=True, slots=True)
class Insight:
    """A detailed page: headline numbers, breakdowns, a daily trend and the latest rows.

    Rows carry metadata only (when, whose account, what kind, what state), never
    the content of a question, a document or a record.
    """

    tiles: Sequence[InsightTile]
    breakdowns: Sequence[InsightBreakdown]
    daily_label: str
    daily: Sequence[tuple[date, int]]
    columns: Sequence[str]
    rows: Sequence[Sequence[str]]


class AccountState(StrEnum):
    """What the user list can be narrowed to."""

    ACTIVE = "active"  # can sign in: not suspended, not locked
    SUSPENDED = "suspended"
    LOCKED = "locked"  # locked out after failed sign-ins, for now
    UNVERIFIED = "unverified"  # email not yet confirmed
    NO_CONSENT = "no_consent"  # has not consented to document processing


class UserSort(StrEnum):
    """How the user list is ordered."""

    NEWEST = "newest"
    OLDEST = "oldest"
    NAME = "name"
    LAST_SEEN = "last_seen"


@dataclass(frozen=True, slots=True)
class UserFilter:
    """Narrowing and ordering for the user list; the defaults show everyone, newest first."""

    search: str = ""
    role: UserRole | None = None
    state: AccountState | None = None
    sort: UserSort = UserSort.NEWEST


@dataclass(frozen=True, slots=True)
class UserPage:
    """A page of the user list and how many accounts match in all."""

    rows: Sequence[UserRow]
    total: int


@dataclass(frozen=True, slots=True)
class AuditRow:
    """One audit entry, with the actor's email for display."""

    entry_id: UUID
    occurred_at: datetime
    action: str
    actor_id: UUID | None
    actor_email: str | None
    details: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class EscalationRow:
    """Work FinBot handed to a human: an unanswered question or an escalated finding."""

    kind: str
    subject_id: UUID
    user_id: UUID
    user_email: str
    occurred_at: datetime
    reason: str
    summary: str


class IAdminQueries(Protocol):
    """Platform-wide reads for Platform Admins only."""

    async def counts(self) -> PlatformCounts:
        """Every count the overview shows."""
        ...

    async def daily_activity(self, since: date) -> Sequence[DailyActivity]:
        """One row per day from ``since`` to today, zero-filled."""
        ...

    async def users(self, query: UserFilter, *, now: datetime, limit: int, offset: int) -> UserPage:
        """Accounts matching ``query``; ``now`` decides who is locked out."""
        ...

    async def audit(
        self, *, action_prefix: str, actor_id: UUID | None, limit: int
    ) -> Sequence[AuditRow]:
        """The newest audit entries, optionally of one kind or by one actor."""
        ...

    async def insight(self, area: InsightArea, *, since: date, now: datetime) -> Insight:
        """The detailed page for one of the overview's tiles."""
        ...

    async def escalations(self, *, limit: int) -> Sequence[EscalationRow]:
        """Questions FinBot could not answer and findings users escalated, newest first."""
        ...


class ISpendLedger(Protocol):
    """What the language model has cost, from the ledger the worker keeps."""

    def spent_and_budget(self) -> tuple[float, float]:
        """Dollars spent so far and the budget FinBot stops at."""
        ...

    def by_purpose(self) -> Mapping[str, float]:
        """Dollars per purpose (app, evaluation, recording, demo)."""
        ...

    def by_day(self, since: date) -> Mapping[date, float]:
        """Dollars per day from ``since``."""
        ...
