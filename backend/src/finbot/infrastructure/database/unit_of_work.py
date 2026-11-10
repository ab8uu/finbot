"""IUnitOfWork over one SQLAlchemy session and transaction.

Database outages are translated to ``ServiceUnavailableError`` here, once, so
every use case gets UC-01 E2.4 / UC-02 E2.3 / UC-03 E3.5 behaviour - a clean
503 and nothing half-written - without catching driver errors itself.
"""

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
    """Create one per use-case invocation; it is not reusable."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """The session opens on ``__aenter__``."""
        self._session_factory = session_factory
        self._session: AsyncSession | None = None

    @property
    def users(self) -> SqlUserRepository:
        """User aggregate."""
        return SqlUserRepository(self._require_session())

    @property
    def sessions(self) -> SqlSessionRepository:
        """Refresh sessions."""
        return SqlSessionRepository(self._require_session())

    @property
    def email_tokens(self) -> SqlEmailTokenRepository:
        """Email links."""
        return SqlEmailTokenRepository(self._require_session())

    @property
    def audit(self) -> SqlAuditRepository:
        """Audit log."""
        return SqlAuditRepository(self._require_session())

    @property
    def documents(self) -> SqlDocumentRepository:
        """Financial documents and their extracted fields."""
        return SqlDocumentRepository(self._require_session())

    @property
    def jobs(self) -> SqlJobRepository:
        """Background job records."""
        return SqlJobRepository(self._require_session())

    @property
    def transactions(self) -> SqlTransactionRepository:
        """Transaction imports and their records."""
        return SqlTransactionRepository(self._require_session())

    @property
    def reconciliation(self) -> SqlReconciliationRepository:
        """Reconciliation runs, matches and findings."""
        return SqlReconciliationRepository(self._require_session())

    @property
    def knowledge_base(self) -> SqlKnowledgeBaseRepository:
        """Knowledge-base versions and retrieved evidence."""
        return SqlKnowledgeBaseRepository(self._require_session())

    @property
    def tax(self) -> SqlTaxRepository:
        """Tax questions, calculations and verification results."""
        return SqlTaxRepository(self._require_session())

    async def __aenter__(self) -> Self:
        """Open the session; the transaction begins on first use."""
        self._session = self._session_factory()
        return self

    async def commit(self) -> None:
        """Commit, reporting an unreachable database as a service outage."""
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
        """Roll back anything uncommitted and translate connectivity failures."""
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
