from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from finbot.application.conversation_service import ConversationSummary
from finbot.application.tax_calculation_service import (
    CalculationOffer,
    CalculationView,
    SalaryTaxRequest,
)
from finbot.application.tax_question_service import QueryView
from finbot.domain.enums import (
    CalculationOutcome,
    ConversationItemKind,
    EffectiveDateSource,
    QueryLanguage,
    QueryOutcome,
    RetrievalMode,
    RunStatus,
    SupportStatus,
)
from finbot.domain.models.knowledge_base import EvidenceRecord
from finbot.domain.models.tax import Conversation, ConversationItem, TaxCalculation, TaxQuery
from finbot.services.reasoning.calculation_types import SALARY_TAX, InputKind

DISCLAIMER = (
    "FinBot gives decision support, not legal or tax advice. Check important decisions"
    " with a qualified tax professional."
)
MAX_QUESTION_BODY = 4000
ANSWER_OUTCOMES = frozenset({QueryOutcome.ANSWERED, QueryOutcome.DEGRADED_RETRIEVAL})

Question = Annotated[str, StringConstraints(max_length=MAX_QUESTION_BODY)]
TaxYear = Annotated[int, Field(ge=2003, le=9998)]


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class QuestionRequest(_Request):
    question: Question
    tax_year: TaxYear | None = None
    conversation_id: UUID | None = Field(
        default=None, description="An earlier question's conversation, for a follow-up (A3.8)"
    )


class EvidenceResponse(BaseModel):
    evidence_id: UUID
    source_title: str
    section_ref: str
    effective_date: date
    source_url: str
    snippet: str

    @classmethod
    def of(cls, record: EvidenceRecord) -> EvidenceResponse:
        return cls(
            evidence_id=record.evidence_id,
            source_title=record.source_title,
            section_ref=record.section_ref,
            effective_date=record.effective_date,
            source_url=record.source_url,
            snippet=record.snippet,
        )


class CalculationOfferResponse(BaseModel):
    rule_id: str
    tax_year: int | None


class QuestionSummaryResponse(BaseModel):
    query_id: UUID
    conversation_id: UUID
    status: RunStatus
    question: str | None = Field(description="The masked question; null until masked")
    outcome: QueryOutcome | None
    asked_at: datetime

    @classmethod
    def of(cls, query: TaxQuery) -> QuestionSummaryResponse:
        return cls(
            query_id=query.query_id,
            conversation_id=query.conversation_id,
            status=query.status,
            question=query.question_text,
            outcome=query.outcome,
            asked_at=query.asked_at,
        )


class QuestionResponse(QuestionSummaryResponse):
    language: QueryLanguage | None
    tax_year: int | None
    support_status: SupportStatus | None
    answer: str | None = Field(
        description="Present when verification supported it, or as a general reply"
    )
    confidence: float | None
    effective_date: date | None
    effective_date_source: EffectiveDateSource | None
    retrieval_mode: RetrievalMode | None
    citations: list[EvidenceResponse] = Field(description="What a supported answer cites")
    evidence: list[EvidenceResponse] = Field(
        description="What was found, when no answer could be given (E2.4, A2.6)"
    )
    case_summary: dict[str, Any] | None
    follow_up_questions: list[str] = Field(
        default_factory=list, description="What FinBot needs to know to answer fully"
    )
    calculation_offer: CalculationOfferResponse | None
    completed_at: datetime | None
    failure_reason: str | None
    disclaimer: str = DISCLAIMER

    @classmethod
    def of_view(cls, view: QueryView) -> QuestionResponse:
        query = view.query
        shown = [EvidenceResponse.of(record) for record in view.evidence]
        answered = query.outcome in ANSWER_OUTCOMES and (
            query.support_status is SupportStatus.SUPPORTED
        )
        general = query.outcome is QueryOutcome.GENERAL_REPLY and query.support_status is None
        return cls(
            **QuestionSummaryResponse.of(query).model_dump(),
            language=query.language,
            tax_year=query.tax_year,
            support_status=query.support_status,
            answer=query.answer_text if answered or general else None,
            confidence=query.confidence,
            effective_date=query.effective_date,
            effective_date_source=query.effective_date_source,
            retrieval_mode=query.retrieval_mode,
            citations=shown if answered else [],
            evidence=[] if answered else shown,
            case_summary=None
            if query.escalation_payload is None
            else dict(query.escalation_payload),
            follow_up_questions=list(query.follow_up_questions),
            calculation_offer=CalculationOfferResponse(rule_id=SALARY_TAX, tax_year=query.tax_year)
            if query.wants_calculation and query.is_finished
            else None,
            completed_at=query.completed_at,
            failure_reason=query.failure_reason,
        )


class CalculationInputResponse(BaseModel):
    name: str
    kind: InputKind
    required: bool
    label: str
    prefill: str | None = Field(description="From a confirmed certificate, to confirm (A1.5)")


class CalculationTypeResponse(BaseModel):
    rule_id: str
    title: str
    tax_years: list[int] = Field(description="Years a tested rule version covers")
    inputs: list[CalculationInputResponse]
    prefill_document_id: UUID | None

    @classmethod
    def of(cls, offer: CalculationOffer) -> CalculationTypeResponse:
        values = offer.prefill.values if offer.prefill is not None else {}
        return cls(
            rule_id=offer.kind.rule_id,
            title=offer.kind.title,
            tax_years=list(offer.tax_years),
            inputs=[
                CalculationInputResponse(
                    name=spec.name,
                    kind=spec.kind,
                    required=spec.required,
                    label=spec.label,
                    prefill=values.get(spec.name),
                )
                for spec in offer.kind.inputs
            ],
            prefill_document_id=None if offer.prefill is None else offer.prefill.document_id,
        )


class CalculationRequest(_Request):
    rule_id: str = SALARY_TAX
    tax_year: TaxYear
    taxable_income: Decimal = Field(allow_inf_nan=False)
    salary_exceeds_75_percent: bool
    tax_already_deducted: Decimal | None = Field(default=None, allow_inf_nan=False)

    def to_request(self) -> SalaryTaxRequest:
        return SalaryTaxRequest(
            tax_year=self.tax_year,
            taxable_income=self.taxable_income,
            salary_exceeds_75_percent=self.salary_exceeds_75_percent,
            tax_already_deducted=self.tax_already_deducted,
            rule_id=self.rule_id,
        )


class CalculationStepResponse(BaseModel):
    description: str
    amount: Decimal


class CalculationSummaryResponse(BaseModel):
    calculation_id: UUID
    status: RunStatus
    rule_id: str
    tax_year: int
    outcome: CalculationOutcome | None
    result: Decimal | None
    requested_at: datetime

    @classmethod
    def of(cls, calculation: TaxCalculation) -> CalculationSummaryResponse:
        return cls(
            calculation_id=calculation.calculation_id,
            status=calculation.status,
            rule_id=calculation.rule_id,
            tax_year=calculation.tax_year,
            outcome=calculation.outcome,
            result=calculation.result,
            requested_at=calculation.requested_at,
        )


class CalculationResponse(CalculationSummaryResponse):
    rule_version: str | None
    effective_date: date | None
    inputs: dict[str, str]
    balance: Decimal | None = Field(description="Positive is payable, negative refundable")
    steps: list[CalculationStepResponse]
    explanation: str | None = Field(description="Present only when verification supported it")
    citations: list[EvidenceResponse]
    case_summary: dict[str, Any] | None
    completed_at: datetime | None
    failure_reason: str | None
    disclaimer: str = DISCLAIMER

    @classmethod
    def of_view(cls, view: CalculationView) -> CalculationResponse:
        calculation = view.calculation
        explained = calculation.outcome is CalculationOutcome.CALCULATED
        return cls(
            **CalculationSummaryResponse.of(calculation).model_dump(),
            rule_version=calculation.rule_version,
            effective_date=calculation.effective_date,
            inputs=dict(calculation.input_values),
            balance=calculation.balance,
            steps=[
                CalculationStepResponse(description=s.description, amount=s.amount)
                for s in calculation.steps
            ],
            explanation=calculation.explanation_text if explained else None,
            citations=[EvidenceResponse.of(record) for record in view.evidence],
            case_summary=None
            if calculation.escalation_payload is None
            else dict(calculation.escalation_payload),
            completed_at=calculation.completed_at,
            failure_reason=calculation.failure_reason,
        )


class ConversationResponse(BaseModel):
    conversation_id: UUID
    created_at: datetime

    @classmethod
    def of(cls, conversation: Conversation) -> ConversationResponse:
        return cls(conversation_id=conversation.conversation_id, created_at=conversation.created_at)


class ConversationSummaryResponse(BaseModel):
    conversation_id: UUID
    title: str
    last_activity_at: datetime

    @classmethod
    def of(cls, summary: ConversationSummary) -> ConversationSummaryResponse:
        return cls(
            conversation_id=summary.conversation_id,
            title=summary.title,
            last_activity_at=summary.last_activity_at,
        )


class ConversationRenameRequest(_Request):
    title: Annotated[str, StringConstraints(min_length=1, max_length=200)]


class ConversationItemRequest(_Request):
    kind: ConversationItemKind
    subject_id: UUID


class ConversationItemResponse(BaseModel):
    item_id: UUID
    kind: ConversationItemKind
    subject_id: UUID
    created_at: datetime

    @classmethod
    def of(cls, item: ConversationItem) -> ConversationItemResponse:
        return cls(
            item_id=item.item_id,
            kind=item.kind,
            subject_id=item.subject_id,
            created_at=item.created_at,
        )
