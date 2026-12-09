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
    @property
    def users(self) -> IUserRepository: ...

    @property
    def sessions(self) -> ISessionRepository: ...

    @property
    def email_tokens(self) -> IEmailTokenRepository: ...

    @property
    def audit(self) -> IAuditRepository: ...

    @property
    def documents(self) -> IDocumentRepository: ...

    @property
    def jobs(self) -> IJobRepository: ...

    @property
    def transactions(self) -> ITransactionRepository: ...

    @property
    def reconciliation(self) -> IReconciliationRepository: ...

    @property
    def knowledge_base(self) -> IKnowledgeBaseRepository: ...

    @property
    def tax(self) -> ITaxRepository: ...

    async def commit(self) -> None: ...

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...


UnitOfWorkFactory = Callable[[], IUnitOfWork]
