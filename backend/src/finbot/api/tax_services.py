"""What the M5 router needs (UC-10, UC-11), built once by the composition root."""

from __future__ import annotations

from dataclasses import dataclass

from finbot.api.account_services import RateLimit
from finbot.application.conversation_service import ConversationService
from finbot.application.tax_calculation_service import TaxCalculationService
from finbot.application.tax_question_service import TaxQuestionService
from finbot.interfaces.rate_limiter import IRateLimiter


@dataclass(frozen=True, slots=True)
class TaxServices:
    """Application services for UC-10 and UC-11, and the question throttle."""

    questions: TaxQuestionService
    conversations: ConversationService
    calculations: TaxCalculationService
    rate_limiter: IRateLimiter
    question_limit: RateLimit
