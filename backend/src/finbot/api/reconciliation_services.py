"""What the M3 routers need (UC-07 to UC-09), built once by the composition root."""

from __future__ import annotations

from dataclasses import dataclass

from finbot.api.account_services import RateLimit
from finbot.application.finding_service import FindingService
from finbot.application.reconciliation_service import ReconciliationService
from finbot.application.reconciliation_views import ReconciliationQueryService
from finbot.application.statement_import_service import StatementImportService
from finbot.application.transaction_import_service import TransactionImportService
from finbot.interfaces.rate_limiter import IRateLimiter


@dataclass(frozen=True, slots=True)
class ReconciliationServices:
    """Application services for UC-07 to UC-09, and the import throttle."""

    imports: TransactionImportService
    runs: ReconciliationService
    queries: ReconciliationQueryService
    findings: FindingService
    statements: StatementImportService
    rate_limiter: IRateLimiter
    import_limit: RateLimit
