"""The admin overview's detailed pages: accounts, questions, documents, reconciliations.

Each page is a handful of grouped queries. Rows show metadata only - when,
whose account, what kind, what state - never a question's text, a document's
values or a bank record.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import ColumnElement, Select, cast, distinct, func, select, true
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute
from sqlalchemy.sql.sqltypes import Date

from finbot.domain.enums import DocumentStatus, QueryOutcome, RunStatus, SupportStatus
from finbot.infrastructure.database.tables import (
    audit_log_entry,
    document,
    reconciliation,
    tax,
    transaction,
    user,
)
from finbot.interfaces.admin_queries import (
    Insight,
    InsightArea,
    InsightBreakdown,
    InsightTile,
)

RECENT_ROWS = 50
# Durations under two minutes read best in seconds.
MINUTES_FROM_SECONDS = 120
_ANSWERED = (QueryOutcome.ANSWERED, QueryOutcome.DEGRADED_RETRIEVAL)
_WORKING = (RunStatus.QUEUED, RunStatus.RUNNING)
_DOCUMENT_WORKING = (DocumentStatus.UPLOADED, DocumentStatus.MASKED, DocumentStatus.EXTRACTING)


async def build_insight(
    session: AsyncSession, area: InsightArea, *, since: date, now: datetime
) -> Insight:
    """The detailed page for one area."""
    builders: dict[InsightArea, Callable[[_Reader], Awaitable[Insight]]] = {
        InsightArea.ACCOUNTS: _accounts,
        InsightArea.QUESTIONS: _questions,
        InsightArea.DOCUMENTS: _documents,
        InsightArea.RECONCILIATIONS: _reconciliations,
    }
    return await builders[area](_Reader(session, since, now))


class _Reader:
    """Small helpers over one session."""

    def __init__(self, session: AsyncSession, since: date, now: datetime) -> None:
        self.session = session
        self.since = since
        self.now = now
        self.start = datetime.combine(since, time.min, tzinfo=UTC)

    async def scalar(self, statement: Select[Any]) -> int:
        return int((await self.session.execute(statement)).scalar_one() or 0)

    async def number(self, statement: Select[Any]) -> float | None:
        value = (await self.session.execute(statement)).scalar_one()
        return None if value is None else float(value)

    async def grouped(
        self,
        column: InstrumentedAttribute[Any],
        *,
        empty: str = "Not set",
        where: ColumnElement[bool] | None = None,
    ) -> dict[str, int]:
        rows = await self.session.execute(
            select(column, func.count()).where(true() if where is None else where).group_by(column)
        )
        found = {_label(key, empty): int(count) for key, count in rows.all()}
        return dict(sorted(found.items(), key=lambda item: -item[1]))

    async def daily(self, column: InstrumentedAttribute[datetime]) -> list[tuple[date, int]]:
        day = cast(column, Date)
        rows = await self.session.execute(
            select(day, func.count()).where(column >= self.start).group_by(day)
        )
        counts: Mapping[date, int] = {key: int(count) for key, count in rows.all()}
        days = (self.now.date() - self.since).days + 1
        return [
            (self.since + timedelta(days=i), counts.get(self.since + timedelta(days=i), 0))
            for i in range(days)
        ]


async def _accounts(read: _Reader) -> Insight:
    users = user.User
    total = await read.scalar(select(func.count()).select_from(users))
    confirmed = await read.scalar(select(func.count()).where(users.email_verified_at.is_not(None)))
    consented = await read.scalar(select(func.count()).where(users.consent_granted_at.is_not(None)))
    entries = audit_log_entry.AuditLogEntry
    active = await read.scalar(
        select(func.count(distinct(entries.actor_id))).where(
            entries.timestamp >= read.start, entries.actor_id.is_not(None)
        )
    )
    locked = await read.scalar(select(func.count()).where(users.locked_until > read.now))
    suspended = await read.scalar(select(func.count()).where(users.suspended_at.is_not(None)))
    asked = await read.scalar(select(func.count(distinct(tax.TaxQuery.user_id))))
    uploaded = await read.scalar(select(func.count(distinct(document.FinancialDocument.user_id))))
    reconciled = await read.scalar(
        select(func.count(distinct(reconciliation.ReconciliationRun.user_id)))
    )
    recent = await read.session.execute(
        select(users).order_by(users.created_at.desc()).limit(RECENT_ROWS)
    )
    return Insight(
        tiles=[
            InsightTile("Accounts", str(total)),
            InsightTile("Email confirmed", str(confirmed), _share(confirmed, total)),
            InsightTile("Gave consent", str(consented), _share(consented, total)),
            InsightTile("Active in the last 30 days", str(active), _share(active, total)),
            InsightTile("Locked out now", str(locked), "after repeated wrong passwords"),
            InsightTile("Suspended", str(suspended)),
        ],
        breakdowns=[
            InsightBreakdown("By role", await read.grouped(users.role)),
            InsightBreakdown(
                "How far people get",
                {
                    "Signed up": total,
                    "Confirmed email": confirmed,
                    "Gave consent": consented,
                    "Asked a question": asked,
                    "Uploaded a document": uploaded,
                    "Ran a reconciliation": reconciled,
                },
            ),
        ],
        daily_label="New accounts per day",
        daily=await read.daily(users.created_at),
        columns=["Joined", "Name", "Email", "Role", "Email confirmed", "Consent"],
        rows=[
            [
                _when(u.created_at),
                u.full_name,
                u.email,
                _label(u.role),
                "Yes" if u.email_verified_at is not None else "No",
                "Yes" if u.consent_granted_at is not None else "No",
            ]
            for u in recent.scalars().all()
        ],
    )


async def _questions(read: _Reader) -> Insight:
    queries = tax.TaxQuery
    total = await read.scalar(select(func.count()).select_from(queries))
    answered = await read.scalar(select(func.count()).where(queries.outcome.in_(_ANSWERED)))
    verified = await read.scalar(
        select(func.count()).where(queries.support_status == SupportStatus.SUPPORTED)
    )
    escalated = await read.scalar(
        select(func.count()).where(queries.outcome == QueryOutcome.ESCALATED_UNSUPPORTED)
    )
    working = await read.scalar(select(func.count()).where(queries.status.in_(_WORKING)))
    failed = await read.scalar(select(func.count()).where(queries.status == RunStatus.FAILED))
    seconds = func.extract("epoch", queries.completed_at - queries.asked_at)
    typical = await read.number(
        select(func.percentile_cont(0.5).within_group(seconds)).where(
            queries.completed_at.is_not(None)
        )
    )
    recent = await read.session.execute(
        select(queries, user.User.email)
        .join(user.User, user.User.user_id == queries.user_id)
        .order_by(queries.asked_at.desc())
        .limit(RECENT_ROWS)
    )
    return Insight(
        tiles=[
            InsightTile("Questions", str(total)),
            InsightTile("Answered", str(answered), _share(answered, total)),
            InsightTile("Fully verified", str(verified), _share(verified, total)),
            InsightTile("Escalated to a person", str(escalated), _share(escalated, total)),
            InsightTile("Typical answer time", _duration(typical), "median"),
            InsightTile("In progress / failed", f"{working} / {failed}"),
        ],
        breakdowns=[
            InsightBreakdown("Outcome", await read.grouped(queries.outcome, empty="Pending")),
            InsightBreakdown(
                "Verification", await read.grouped(queries.support_status, empty="Not checked")
            ),
            InsightBreakdown("Language", await read.grouped(queries.language, empty="Unknown")),
            InsightBreakdown(
                "Tax year asked about", await read.grouped(queries.tax_year, empty="Not chosen")
            ),
            InsightBreakdown(
                "Retrieval", await read.grouped(queries.retrieval_mode, empty="None needed")
            ),
            InsightBreakdown("Processing", await read.grouped(queries.status)),
        ],
        daily_label="Questions per day",
        daily=await read.daily(queries.asked_at),
        columns=["Asked", "Account", "Language", "Tax year", "Outcome", "Verified", "Took"],
        rows=[
            [
                _when(q.asked_at),
                email,
                _label(q.language, "-"),
                "-" if q.tax_year is None else str(q.tax_year),
                _label(q.outcome, "Pending"),
                _label(q.support_status, "-"),
                _took(q.asked_at, q.completed_at),
            ]
            for q, email in recent.all()
        ],
    )


async def _documents(read: _Reader) -> Insight:
    documents = document.FinancialDocument
    total = await read.scalar(select(func.count()).select_from(documents))
    confirmed = await read.scalar(
        select(func.count()).where(documents.status == DocumentStatus.EXTRACTED)
    )
    review = await read.scalar(
        select(func.count()).where(documents.status == DocumentStatus.NEEDS_REVIEW)
    )
    working = await read.scalar(select(func.count()).where(documents.status.in_(_DOCUMENT_WORKING)))
    rejected = await read.scalar(
        select(func.count()).where(documents.status == DocumentStatus.REJECTED)
    )
    pages = await read.number(select(func.sum(documents.page_count)))
    confidence = await read.number(
        select(func.avg(documents.confidence_score)).where(documents.confidence_score.is_not(None))
    )
    recent = await read.session.execute(
        select(documents, user.User.email)
        .join(user.User, user.User.user_id == documents.user_id)
        .order_by(documents.uploaded_at.desc())
        .limit(RECENT_ROWS)
    )
    return Insight(
        tiles=[
            InsightTile("Documents", str(total)),
            InsightTile("Read and confirmed", str(confirmed), _share(confirmed, total)),
            InsightTile("Waiting for the user's review", str(review)),
            InsightTile("Being read now", str(working)),
            InsightTile("Rejected", str(rejected), _share(rejected, total)),
            InsightTile(
                "Pages read",
                str(int(pages or 0)),
                "" if confidence is None else f"average confidence {confidence:.0%}",
            ),
        ],
        breakdowns=[
            InsightBreakdown("State", await read.grouped(documents.status)),
            InsightBreakdown("Kind", await read.grouped(documents.document_type)),
            InsightBreakdown("Tax year", await read.grouped(documents.tax_year)),
            InsightBreakdown("File type", await read.grouped(documents.mime_type)),
            InsightBreakdown(
                "Why rejected",
                await read.grouped(
                    documents.rejection_reason, where=documents.rejection_reason.is_not(None)
                ),
            ),
        ],
        daily_label="Uploads per day",
        daily=await read.daily(documents.uploaded_at),
        columns=["Uploaded", "Account", "Kind", "Tax year", "State", "Pages", "Confidence"],
        rows=[
            [
                _when(d.uploaded_at),
                email,
                _label(d.document_type),
                str(d.tax_year),
                _label(d.status),
                "-" if d.page_count is None else str(d.page_count),
                "-" if d.confidence_score is None else f"{d.confidence_score:.0%}",
            ]
            for d, email in recent.all()
        ],
    )


async def _reconciliations(read: _Reader) -> Insight:
    runs = reconciliation.ReconciliationRun
    findings = reconciliation.DiscrepancyFinding
    total = await read.scalar(select(func.count()).select_from(runs))
    completed = await read.scalar(select(func.count()).where(runs.status == RunStatus.COMPLETED))
    found = await read.scalar(select(func.count()).select_from(findings))
    open_findings = await read.scalar(
        select(func.count()).where(findings.resolution_status == "OPEN")
    )
    records = await read.number(select(func.sum(runs.record_count)))
    matched = await read.number(select(func.sum(runs.matched_count)))
    entries = await read.number(select(func.sum(runs.entry_count)))
    imports = await read.scalar(select(func.count()).select_from(transaction.TransactionImport))
    recent = await read.session.execute(
        select(runs, user.User.email)
        .join(user.User, user.User.user_id == runs.user_id)
        .order_by(runs.requested_at.desc())
        .limit(RECENT_ROWS)
    )
    return Insight(
        tiles=[
            InsightTile("Reconciliations", str(total)),
            InsightTile("Completed", str(completed), _share(completed, total)),
            InsightTile("Findings", str(found)),
            InsightTile("Still open", str(open_findings), _share(open_findings, found)),
            InsightTile(
                "Bank records compared",
                str(int(records or 0)),
                f"{int(matched or 0)} of {int(entries or 0)} certified entries matched",
            ),
            InsightTile("Bank record imports", str(imports)),
        ],
        breakdowns=[
            InsightBreakdown("Run state", await read.grouped(runs.status)),
            InsightBreakdown("Findings by kind", await read.grouped(findings.finding_type)),
            InsightBreakdown("Findings by severity", await read.grouped(findings.severity)),
            InsightBreakdown(
                "Findings by decision", await read.grouped(findings.resolution_status)
            ),
            InsightBreakdown(
                "Imports by state", await read.grouped(transaction.TransactionImport.status)
            ),
        ],
        daily_label="Reconciliations per day",
        daily=await read.daily(runs.requested_at),
        columns=["Requested", "Account", "State", "Records", "Matched", "Findings", "Took"],
        rows=[
            [
                _when(r.requested_at),
                email,
                _label(r.status),
                str(r.record_count),
                f"{r.matched_count} of {r.entry_count}",
                str(r.finding_count),
                _took(r.requested_at, r.completed_at),
            ]
            for r, email in recent.all()
        ],
    )


def _label(key: object, empty: str = "Not set") -> str:
    if key is None:
        return empty
    return str(getattr(key, "value", key))


def _share(part: int, whole: int) -> str:
    return "" if whole == 0 else f"{part / whole:.0%} of all"


def _when(moment: datetime) -> str:
    return moment.isoformat()


def _duration(seconds: float | None) -> str:
    if seconds is None:
        return "-"
    if seconds < MINUTES_FROM_SECONDS:
        return f"{seconds:.0f} s"
    return f"{seconds / 60:.1f} min"


def _took(started: datetime, finished: datetime | None) -> str:
    return "-" if finished is None else _duration((finished - started).total_seconds())


__all__: Sequence[str] = ["build_insight"]
