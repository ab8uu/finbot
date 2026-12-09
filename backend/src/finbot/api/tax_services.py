from __future__ import annotations

from dataclasses import dataclass

from finbot.api.account_services import RateLimit
from finbot.application.conversation_service import ConversationService
from finbot.application.tax_calculation_service import TaxCalculationService
from finbot.application.tax_question_service import TaxQuestionService
from finbot.interfaces.rate_limiter import IRateLimiter


@dataclass(frozen=True, slots=True)
class TaxServices:
    questions: TaxQuestionService
    conversations: ConversationService
    calculations: TaxCalculationService
    rate_limiter: IRateLimiter
    question_limit: RateLimit
