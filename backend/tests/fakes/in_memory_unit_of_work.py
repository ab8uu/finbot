"""In-memory IUnitOfWork with real transaction semantics.

Each unit works on a copy of the store and only replaces the store on
``commit``, so tests of "nothing partial is stored" are meaningful here too.
Domain models are frozen, so copying the dictionaries is a full snapshot.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from types import TracebackType
from typing import Self
from uuid import UUID

from finbot.domain.enums import DocumentStatus, EmailTokenPurpose, JobStatus
from finbot.domain.exceptions import DuplicateEmailError, ServiceUnavailableError
from finbot.domain.models.audit import AuditEntry
from finbot.domain.models.credentials import EmailToken, RefreshSession
from finbot.domain.models.document import FinancialDocument
from finbot.domain.models.extracted_field import ExtractedField
from finbot.domain.models.job import Job
from finbot.domain.models.user import User
from tests.fakes.in_memory_knowledge_base import (
    InMemoryKnowledgeBaseRepository,
    KnowledgeBaseState,
)
from tests.fakes.in_memory_reconciliation import (
    InMemoryReconciliationRepository,
    InMemoryTransactionRepository,
    ReconciliationState,
)
from tests.fakes.in_memory_tax import InMemoryTaxRepository, TaxState


@dataclass
class InMemoryState:
    """Everything a unit of work can read and write."""

    users: dict[UUID, User] = field(default_factory=dict)
    sessions: dict[UUID, RefreshSession] = field(default_factory=dict)
    email_tokens: dict[UUID, EmailToken] = field(default_factory=dict)
    audit: list[AuditEntry] = field(default_factory=list)
    documents: dict[UUID, FinancialDocument] = field(default_factory=dict)
    fields: dict[UUID, list[ExtractedField]] = field(default_factory=dict)
    jobs: dict[UUID, Job] = field(default_factory=dict)
    reconciliation: ReconciliationState = field(default_factory=ReconciliationState)
    knowledge_base: KnowledgeBaseState = field(default_factory=KnowledgeBaseState)
    tax: TaxState = field(default_factory=TaxState)

    def copy(self) -> InMemoryState:
        return InMemoryState(
            dict(self.users),
            dict(self.sessions),
            dict(self.email_tokens),
            list(self.audit),
            dict(self.documents),
            {document_id: list(found) for document_id, found in self.fields.items()},
            dict(self.jobs),
            self.reconciliation.copy(),
            self.knowledge_base.copy(),
            self.tax.copy(),
        )


@dataclass
class InMemoryStore:
    """The committed state, plus switches to simulate an unavailable database."""

    state: InMemoryState = field(default_factory=InMemoryState)
    is_unavailable: bool = False
    commits: int = 0

    def audit_actions(self) -> list[str]:
        return [entry.action.value for entry in self.state.audit]


class InMemoryUserRepository:
    def __init__(self, state: InMemoryState) -> None:
        self._state = state

    async def add(self, user: User) -> None:
        if any(existing.email == user.email for existing in self._state.users.values()):
            raise DuplicateEmailError("email already registered")
        self._state.users[user.user_id] = user

    async def get(self, user_id: UUID, *, for_update: bool = False) -> User | None:
        return self._state.users.get(user_id)

    async def get_by_email(self, email: str, *, for_update: bool = False) -> User | None:
        return next((u for u in self._state.users.values() if u.email == email), None)

    async def save(self, user: User) -> None:
        if user.user_id not in self._state.users:
            raise LookupError("cannot save a user that was never added")
        self._state.users[user.user_id] = user


class InMemorySessionRepository:
    def __init__(self, state: InMemoryState) -> None:
        self._state = state

    async def add(self, session: RefreshSession) -> None:
        self._state.sessions[session.token_id] = session

    async def get_by_hash(
        self, token_hash: str, *, for_update: bool = False
    ) -> RefreshSession | None:
        return next((s for s in self._state.sessions.values() if s.token_hash == token_hash), None)

    async def revoke(self, token_id: UUID, at: datetime) -> None:
        session = self._state.sessions[token_id]
        if session.revoked_at is None:
            self._state.sessions[token_id] = replace(session, revoked_at=at)

    async def revoke_all_for_user(self, user_id: UUID, at: datetime) -> int:
        active = [
            s
            for s in self._state.sessions.values()
            if s.user_id == user_id and s.revoked_at is None
        ]
        for session in active:
            self._state.sessions[session.token_id] = replace(session, revoked_at=at)
        return len(active)

    async def count_active_for_user(self, user_id: UUID, now: datetime) -> int:
        return sum(
            1 for s in self._state.sessions.values() if s.user_id == user_id and s.is_active(now)
        )


class InMemoryEmailTokenRepository:
    def __init__(self, state: InMemoryState) -> None:
        self._state = state

    async def add(self, token: EmailToken) -> None:
        self._state.email_tokens[token.token_id] = token

    async def get_by_hash(self, token_hash: str, *, for_update: bool = False) -> EmailToken | None:
        tokens = self._state.email_tokens.values()
        return next((t for t in tokens if t.token_hash == token_hash), None)

    async def consume(self, token_id: UUID, at: datetime) -> None:
        token = self._state.email_tokens[token_id]
        if token.consumed_at is None:
            self._state.email_tokens[token_id] = replace(token, consumed_at=at)

    async def consume_unused_for_user(
        self, user_id: UUID, purpose: EmailTokenPurpose, at: datetime
    ) -> int:
        unused = [
            t
            for t in self._state.email_tokens.values()
            if t.user_id == user_id and t.purpose is purpose and t.consumed_at is None
        ]
        for token in unused:
            self._state.email_tokens[token.token_id] = replace(token, consumed_at=at)
        return len(unused)


class InMemoryAuditRepository:
    def __init__(self, state: InMemoryState) -> None:
        self._state = state

    async def record(self, entry: AuditEntry) -> None:
        self._state.audit.append(entry)


class InMemoryDocumentRepository:
    def __init__(self, state: InMemoryState) -> None:
        self._state = state

    async def add(self, document: FinancialDocument) -> None:
        self._state.documents[document.document_id] = document

    async def get(self, document_id: UUID, *, for_update: bool = False) -> FinancialDocument | None:
        return self._state.documents.get(document_id)

    async def list_for_user(self, user_id: UUID) -> Sequence[FinancialDocument]:
        mine = [
            d
            for d in self._state.documents.values()
            if d.user_id == user_id and d.status is not DocumentStatus.DISCARDED
        ]
        return sorted(mine, key=lambda d: d.uploaded_at, reverse=True)

    async def list_undiscarded_for_user(
        self, user_id: UUID, *, for_update: bool = False
    ) -> Sequence[FinancialDocument]:
        return [
            d
            for d in self._state.documents.values()
            if d.user_id == user_id and d.status is not DocumentStatus.DISCARDED
        ]

    async def save(self, document: FinancialDocument) -> None:
        if document.document_id not in self._state.documents:
            raise LookupError("cannot save a document that was never added")
        self._state.documents[document.document_id] = document

    async def replace_fields(self, document_id: UUID, fields: Sequence[ExtractedField]) -> None:
        self._state.fields[document_id] = list(fields)

    async def list_fields(self, document_id: UUID) -> Sequence[ExtractedField]:
        return list(self._state.fields.get(document_id, []))

    async def save_field(self, field: ExtractedField) -> None:
        found = self._state.fields.get(field.document_id, [])
        index = next(i for i, existing in enumerate(found) if existing.field_id == field.field_id)
        found[index] = field

    async def delete_fields(self, document_id: UUID) -> None:
        self._state.fields.pop(document_id, None)


class InMemoryJobRepository:
    def __init__(self, state: InMemoryState) -> None:
        self._state = state

    async def add(self, job: Job) -> None:
        self._state.jobs[job.job_id] = job

    async def get(self, job_id: UUID, *, for_update: bool = False) -> Job | None:
        return self._state.jobs.get(job_id)

    async def save(self, job: Job) -> None:
        if job.job_id not in self._state.jobs:
            raise LookupError("cannot save a job that was never added")
        self._state.jobs[job.job_id] = job

    async def list_stalled(
        self, *, queued_before: datetime, started_before: datetime
    ) -> Sequence[Job]:
        return [
            j
            for j in self._state.jobs.values()
            if (j.status is JobStatus.QUEUED and j.queued_at < queued_before)
            or (
                j.status is JobStatus.RUNNING
                and j.started_at is not None
                and j.started_at < started_before
            )
        ]

    async def list_unfinished_for_user(self, user_id: UUID) -> Sequence[Job]:
        unfinished = {JobStatus.QUEUED, JobStatus.RUNNING}
        return [
            j for j in self._state.jobs.values() if j.user_id == user_id and j.status in unfinished
        ]


class InMemoryUnitOfWork:
    """Works on a snapshot; ``commit`` publishes it, leaving without commit discards it."""

    def __init__(self, store: InMemoryStore) -> None:
        self._store = store
        self._working = store.state.copy()

    @property
    def users(self) -> InMemoryUserRepository:
        return InMemoryUserRepository(self._working)

    @property
    def sessions(self) -> InMemorySessionRepository:
        return InMemorySessionRepository(self._working)

    @property
    def email_tokens(self) -> InMemoryEmailTokenRepository:
        return InMemoryEmailTokenRepository(self._working)

    @property
    def audit(self) -> InMemoryAuditRepository:
        return InMemoryAuditRepository(self._working)

    @property
    def documents(self) -> InMemoryDocumentRepository:
        return InMemoryDocumentRepository(self._working)

    @property
    def jobs(self) -> InMemoryJobRepository:
        return InMemoryJobRepository(self._working)

    @property
    def transactions(self) -> InMemoryTransactionRepository:
        return InMemoryTransactionRepository(self._working.reconciliation)

    @property
    def reconciliation(self) -> InMemoryReconciliationRepository:
        return InMemoryReconciliationRepository(self._working.reconciliation)

    @property
    def knowledge_base(self) -> InMemoryKnowledgeBaseRepository:
        return InMemoryKnowledgeBaseRepository(self._working.knowledge_base)

    @property
    def tax(self) -> InMemoryTaxRepository:
        return InMemoryTaxRepository(self._working.tax)

    async def commit(self) -> None:
        if self._store.is_unavailable:
            raise ServiceUnavailableError("simulated database outage")
        self._store.state = self._working.copy()
        self._store.commits += 1

    async def __aenter__(self) -> Self:
        if self._store.is_unavailable:
            raise ServiceUnavailableError("simulated database outage")
        self._working = self._store.state.copy()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._working = self._store.state.copy()
