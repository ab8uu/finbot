"""One transaction spanning every repository a use case touches.

A use case either commits all of its writes - the record, its audit entry,
its tokens - or none of them. That is how "no partial account is stored"
(UC-01 E2.4) and "the change is rejected in full" (UC-03 E3.5) are guaranteed.
"""

from __future__ import annotations

from collections.abc import Callable
from types import TracebackType
from typing import Protocol, Self

from finbot.interfaces.repositories.audit_repository import IAuditRepository
from finbot.interfaces.repositories.document_repository import IDocumentRepository
from finbot.interfaces.repositories.email_token_repository import IEmailTokenRepository
from finbot.interfaces.repositories.job_repository import IJobRepository
from finbot.interfaces.repositories.knowledge_base_repository import IKnowledgeBaseRepository
from finbot.interfaces.repositories.reconciliation_repository import IReconciliationRepository
from finbot.interfaces.repositories.session_repository import ISessionRepository
from finbot.interfaces.repositories.tax_repository import ITaxRepository
from finbot.interfaces.repositories.transaction_repository import ITransactionRepository
from finbot.interfaces.repositories.user_repository import IUserRepository


class IUnitOfWork(Protocol):
    """Repositories sharing one transaction. Leaving without ``commit`` rolls back."""

    @property
    def users(self) -> IUserRepository:
        """User aggregate."""
        ...

    @property
    def sessions(self) -> ISessionRepository:
        """Refresh sessions."""
        ...

    @property
    def email_tokens(self) -> IEmailTokenRepository:
        """Email links."""
        ...

    @property
    def audit(self) -> IAuditRepository:
        """Audit log."""
        ...

    @property
    def documents(self) -> IDocumentRepository:
        """Financial documents and their extracted fields."""
        ...

    @property
    def jobs(self) -> IJobRepository:
        """Background job records."""
        ...

    @property
    def transactions(self) -> ITransactionRepository:
        """Transaction imports and their records."""
        ...

    @property
    def reconciliation(self) -> IReconciliationRepository:
        """Reconciliation runs, matches and findings."""
        ...

    @property
    def knowledge_base(self) -> IKnowledgeBaseRepository:
        """Knowledge-base versions and retrieved evidence."""
        ...

    @property
    def tax(self) -> ITaxRepository:
        """Tax questions, calculations and verification results."""
        ...

    async def commit(self) -> None:
        """Make every write in this unit durable."""
        ...

    async def __aenter__(self) -> Self:
        """Begin the transaction."""
        ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Roll back anything not committed."""
        ...


UnitOfWorkFactory = Callable[[], IUnitOfWork]
