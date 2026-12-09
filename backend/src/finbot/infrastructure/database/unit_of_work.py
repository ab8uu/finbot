from __future__ import annotations

from types import TracebackType
from typing import Self

from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from finbot.domain.exceptions import ServiceUnavailableError
from finbot.infrastructure.database.repositories.audit_repository import SqlAuditRepository
from finbot.infrastructure.database.repositories.credential_repositories import (
    SqlEmailTokenRepository,
    SqlSessionRepository,
)
from finbot.infrastructure.database.repositories.document_repository import (
    SqlDocumentRepository,
)
from finbot.infrastructure.database.repositories.job_repository import SqlJobRepository
from finbot.infrastructure.database.repositories.knowledge_base_repository import (
    SqlKnowledgeBaseRepository,
)
from finbot.infrastructure.database.repositories.reconciliation_repository import (
    SqlReconciliationRepository,
)
from finbot.infrastructure.database.repositories.tax_repository import SqlTaxRepository
from finbot.infrastructure.database.repositories.transaction_repository import (
    SqlTransactionRepository,
)
from finbot.infrastructure.database.repositories.user_repository import SqlUserRepository


class SqlAlchemyUnitOfWork:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: AsyncSession | None = None

    @property
    def users(self) -> SqlUserRepository:
        return SqlUserRepository(self._require_session())

    @property
    def sessions(self) -> SqlSessionRepository:
        return SqlSessionRepository(self._require_session())

    @property
    def email_tokens(self) -> SqlEmailTokenRepository:
        return SqlEmailTokenRepository(self._require_session())

    @property
    def audit(self) -> SqlAuditRepository:
        return SqlAuditRepository(self._require_session())

    @property
    def documents(self) -> SqlDocumentRepository:
        return SqlDocumentRepository(self._require_session())

    @property
    def jobs(self) -> SqlJobRepository:
        return SqlJobRepository(self._require_session())

    @property
    def transactions(self) -> SqlTransactionRepository:
        return SqlTransactionRepository(self._require_session())

    @property
    def reconciliation(self) -> SqlReconciliationRepository:
        return SqlReconciliationRepository(self._require_session())

    @property
    def knowledge_base(self) -> SqlKnowledgeBaseRepository:
        return SqlKnowledgeBaseRepository(self._require_session())

    @property
    def tax(self) -> SqlTaxRepository:
        return SqlTaxRepository(self._require_session())

    async def __aenter__(self) -> Self:
        self._session = self._session_factory()
        return self

    async def commit(self) -> None:
        try:
            await self._require_session().commit()
        except (OperationalError, OSError) as error:
            raise ServiceUnavailableError("database unavailable during commit") from error

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        session = self._require_session()
        try:
            await session.rollback()
        finally:
            await session.close()
            self._session = None
        if isinstance(exc, OperationalError | OSError) or _is_connection_error(exc):
            raise ServiceUnavailableError("database unavailable") from exc

    def _require_session(self) -> AsyncSession:
        if self._session is None:
            raise RuntimeError("unit of work used outside 'async with'")
        return self._session


def _is_connection_error(exc: BaseException | None) -> bool:
    return isinstance(exc, DBAPIError) and exc.connection_invalidated
