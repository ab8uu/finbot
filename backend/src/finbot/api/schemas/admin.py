"""Response bodies for the admin dashboard (Platform Admins only)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from finbot.application.admin_service import Overview, RuleStatus
from finbot.domain.enums import UserRole
from finbot.domain.models.user import User
from finbot.interfaces.admin_queries import (
    AuditRow,
    DailyActivity,
    EscalationRow,
    Insight,
    InsightArea,
    UserRow,
)


class CountsResponse(BaseModel):
    """How much of everything there is, by state."""

    users_by_role: dict[str, int]
    users_verified: int
    users_consented: int
    users_locked: int
    users_suspended: int
    documents_by_status: dict[str, int]
    imports_by_status: dict[str, int]
    runs_by_status: dict[str, int]
    findings_by_status: dict[str, int]
    questions_by_outcome: dict[str, int]
    calculations_by_outcome: dict[str, int]
    conversations: int
    jobs_by_status: dict[str, int]


class ActivityResponse(BaseModel):
    """One day of activity."""

    day: date
    registrations: int
    documents: int
    questions: int
    calculations: int

    @classmethod
    def of(cls, row: DailyActivity) -> ActivityResponse:
        """Copy one day."""
        return cls(
            day=row.day,
            registrations=row.registrations,
            documents=row.documents,
            questions=row.questions,
            calculations=row.calculations,
        )


class KnowledgeBaseResponse(BaseModel):
    """The law library retrieval reads."""

    label: str
    coverage_start: date
    coverage_end: date
    provision_count: int
    embedding_model: str
    published_at: datetime | None


class RuleResponse(BaseModel):
    """One tax rule version."""

    rule_id: str
    version: str
    tax_year: int
    active: bool
    failing_case: str | None

    @classmethod
    def of(cls, rule: RuleStatus) -> RuleResponse:
        """Copy one rule's status."""
        return cls(
            rule_id=rule.rule_id,
            version=rule.version,
            tax_year=rule.tax_year,
            active=rule.active,
            failing_case=rule.failing_case,
        )


class SpendResponse(BaseModel):
    """The language model's cost."""

    spent_usd: float
    budget_usd: float
    by_purpose: dict[str, float]
    by_day: dict[date, float]


class OverviewResponse(BaseModel):
    """The dashboard's first page."""

    counts: CountsResponse
    activity: list[ActivityResponse]
    knowledge_base: KnowledgeBaseResponse | None
    rules: list[RuleResponse]
    spend: SpendResponse

    @classmethod
    def of(cls, overview: Overview) -> OverviewResponse:
        """Copy the overview."""
        counts = overview.counts
        kb = overview.knowledge_base
        return cls(
            counts=CountsResponse(
                users_by_role=dict(counts.users_by_role),
                users_verified=counts.users_verified,
                users_consented=counts.users_consented,
                users_locked=counts.users_locked,
                users_suspended=counts.users_suspended,
                documents_by_status=dict(counts.documents_by_status),
                imports_by_status=dict(counts.imports_by_status),
                runs_by_status=dict(counts.runs_by_status),
                findings_by_status=dict(counts.findings_by_status),
                questions_by_outcome=dict(counts.questions_by_outcome),
                calculations_by_outcome=dict(counts.calculations_by_outcome),
                conversations=counts.conversations,
                jobs_by_status=dict(counts.jobs_by_status),
            ),
            activity=[ActivityResponse.of(row) for row in overview.activity],
            knowledge_base=None
            if kb is None
            else KnowledgeBaseResponse(
                label=kb.label,
                coverage_start=kb.coverage_start,
                coverage_end=kb.coverage_end,
                provision_count=kb.provision_count,
                embedding_model=kb.embedding_model,
                published_at=kb.published_at,
            ),
            rules=[RuleResponse.of(rule) for rule in overview.rules],
            spend=SpendResponse(
                spent_usd=overview.spend.spent_usd,
                budget_usd=overview.spend.budget_usd,
                by_purpose=dict(overview.spend.by_purpose),
                by_day=dict(overview.spend.by_day),
            ),
        )


class AdminUserResponse(BaseModel):
    """One account in the user list."""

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

    @classmethod
    def of(cls, row: UserRow) -> AdminUserResponse:
        """Copy one row."""
        return cls(
            user_id=row.user_id,
            full_name=row.full_name,
            email=row.email,
            role=row.role,
            created_at=row.created_at,
            email_verified=row.email_verified,
            consent_granted_at=row.consent_granted_at,
            locked_until=row.locked_until,
            suspended_at=row.suspended_at,
            documents=row.documents,
            questions=row.questions,
            last_seen_at=row.last_seen_at,
        )


class UserPageResponse(BaseModel):
    """A page of accounts."""

    users: list[AdminUserResponse]
    total: int


class UserStateResponse(BaseModel):
    """An account after an admin action."""

    user_id: UUID
    role: UserRole
    locked_until: datetime | None
    suspended_at: datetime | None

    @classmethod
    def of(cls, user: User) -> UserStateResponse:
        """Copy the parts an action changes."""
        return cls(
            user_id=user.user_id,
            role=user.role,
            locked_until=user.locked_until,
            suspended_at=user.suspended_at,
        )


class SignOutResponse(BaseModel):
    """How many sessions an admin ended."""

    sessions_ended: int


class RoleRequest(BaseModel):
    """The role to give an account."""

    model_config = ConfigDict(extra="forbid")

    role: UserRole


class AuditEntryResponse(BaseModel):
    """One audit entry."""

    entry_id: UUID
    occurred_at: datetime
    action: str
    actor_id: UUID | None
    actor_email: str | None
    details: dict[str, Any]

    @classmethod
    def of(cls, row: AuditRow) -> AuditEntryResponse:
        """Copy one entry."""
        return cls(
            entry_id=row.entry_id,
            occurred_at=row.occurred_at,
            action=row.action,
            actor_id=row.actor_id,
            actor_email=row.actor_email,
            details=dict(row.details),
        )


class EscalationResponse(BaseModel):
    """Work FinBot handed to a human."""

    kind: str
    subject_id: UUID
    user_id: UUID
    user_email: str
    occurred_at: datetime
    reason: str
    summary: str

    @classmethod
    def of(cls, row: EscalationRow) -> EscalationResponse:
        """Copy one escalation."""
        return cls(
            kind=row.kind,
            subject_id=row.subject_id,
            user_id=row.user_id,
            user_email=row.user_email,
            occurred_at=row.occurred_at,
            reason=row.reason,
            summary=row.summary,
        )


class InsightTileResponse(BaseModel):
    """One headline number on a detailed page."""

    label: str
    value: str
    note: str


class InsightBreakdownResponse(BaseModel):
    """Counts by one property, largest first."""

    title: str
    counts: dict[str, int]


class InsightDayResponse(BaseModel):
    """One day of the page's trend."""

    day: date
    count: int


class InsightResponse(BaseModel):
    """A detailed page behind one of the overview's tiles; rows are metadata only."""

    area: InsightArea
    tiles: list[InsightTileResponse]
    breakdowns: list[InsightBreakdownResponse]
    daily_label: str
    daily: list[InsightDayResponse]
    columns: list[str]
    rows: list[list[str]]

    @classmethod
    def of(cls, area: InsightArea, insight: Insight) -> InsightResponse:
        """Copy the read model."""
        return cls(
            area=area,
            tiles=[
                InsightTileResponse(label=t.label, value=t.value, note=t.note)
                for t in insight.tiles
            ],
            breakdowns=[
                InsightBreakdownResponse(title=b.title, counts=dict(b.counts))
                for b in insight.breakdowns
            ],
            daily_label=insight.daily_label,
            daily=[InsightDayResponse(day=day, count=count) for day, count in insight.daily],
            columns=list(insight.columns),
            rows=[list(row) for row in insight.rows],
        )
