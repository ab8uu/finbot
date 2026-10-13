"""Everything the document router needs, built once by the composition root."""

from __future__ import annotations

from dataclasses import dataclass

from finbot.api.account_services import RateLimit
from finbot.application.document_query_service import DocumentQueryService
from finbot.application.document_review_service import DocumentReviewService
from finbot.application.document_service import DocumentService
from finbot.interfaces.rate_limiter import IRateLimiter


@dataclass(frozen=True, slots=True)
class DocumentServices:
    """Application services for UC-04 and UC-06, and the upload throttle."""

    documents: DocumentService
    queries: DocumentQueryService
    review: DocumentReviewService
    rate_limiter: IRateLimiter
    upload_limit: RateLimit
