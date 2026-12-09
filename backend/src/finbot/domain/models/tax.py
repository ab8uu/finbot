from __future__ import annotations

import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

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
from finbot.domain.exceptions import FieldValidationError, InvalidRunStateError

MAX_QUESTION_LENGTH = 1000
CANCELLED_BY_CONSENT_WITHDRAWAL = "cancelled: consent withdrawn"
FINISHED = frozenset({RunStatus.COMPLETED, RunStatus.FAILED})


def question_context(query_id: UUID) -> bytes:
    return f"tax-query:{query_id}:question".encode()


def checked_question(text: str) -> str:
    stripped = text.strip()
    if not "".join(c for c in stripped if unicodedata.category(c) != "Cf").strip():
        raise FieldValidationError("question", ["required"])
    if len(stripped) > MAX_QUESTION_LENGTH:
        raise FieldValidationError("question", ["too_long"])
    return stripped


@dataclass(frozen=True, slots=True)
class TaxQuery:
    query_id: UUID
    user_id: UUID
    conversation_id: UUID
    question_text: str | None
    status: RunStatus
    asked_at: datetime
    sealed_question: bytes | None = None
    wrapped_key: bytes | None = None
    language: QueryLanguage | None = None
    tax_year: int | None = None
    answer_text: str | None = None
    confidence: float | None = None
    support_status: SupportStatus | None = None
    outcome: QueryOutcome | None = None
    effective_date: date | None = None
    effective_date_source: EffectiveDateSource | None = None
    retrieval_mode: RetrievalMode | None = None
    escalation_payload: Mapping[str, Any] | None = None
    wants_calculation: bool = False
    question_english: str | None = None
    citations: tuple[UUID, ...] = ()
    follow_up_questions: tuple[str, ...] = ()
    completed_at: datetime | None = None
    failure_reason: str | None = None

    @property
    def is_finished(self) -> bool:
        return self.status in FINISHED

    @property
    def is_masked(self) -> bool:
        return self.question_text is not None

    def started(self) -> TaxQuery:
        if self.is_finished:
            raise InvalidRunStateError("question already answered")
        return replace(self, status=RunStatus.RUNNING)

    def masked(self, text: str) -> TaxQuery:
        if self.is_finished or self.is_masked:
            raise InvalidRunStateError("question already masked")
        return replace(self, question_text=text, sealed_question=None, wrapped_key=None)

    def completed(self, now: datetime, result: QueryResult) -> TaxQuery:
        if self.is_finished:
            raise InvalidRunStateError("question already answered")
        if not self.is_masked:
            raise InvalidRunStateError("question was never masked")
        return replace(
            self,
            status=RunStatus.COMPLETED,
            completed_at=now,
            language=result.language,
            tax_year=result.tax_year,
            answer_text=result.answer_text,
            confidence=result.confidence,
            support_status=result.support_status,
            outcome=result.outcome,
            effective_date=result.effective_date,
            effective_date_source=result.effective_date_source,
            retrieval_mode=result.retrieval_mode,
            escalation_payload=result.escalation_payload,
            wants_calculation=result.wants_calculation,
            question_english=result.question_english,
            citations=result.citations,
            follow_up_questions=result.follow_up_questions,
        )

    def failed(self, now: datetime, reason: str) -> TaxQuery:
        return replace(
            self,
            status=RunStatus.FAILED,
            completed_at=now,
            failure_reason=reason,
            sealed_question=None,
            wrapped_key=None,
        )


@dataclass(frozen=True, slots=True)
class QueryResult:
    language: QueryLanguage
    outcome: QueryOutcome
    tax_year: int | None = None
    answer_text: str | None = None
    confidence: float | None = None
    support_status: SupportStatus | None = None
    effective_date: date | None = None
    effective_date_source: EffectiveDateSource | None = None
    retrieval_mode: RetrievalMode | None = None
    escalation_payload: Mapping[str, Any] | None = None
    wants_calculation: bool = False
    question_english: str | None = None
    citations: tuple[UUID, ...] = ()
    follow_up_questions: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        general = self.outcome is QueryOutcome.GENERAL_REPLY
        if general and (self.support_status is not None or self.citations):
            raise ValueError("a general reply claims no verification and cites no law")
        if (
            self.answer_text is not None
            and not general
            and self.support_status is not SupportStatus.SUPPORTED
        ):
            raise ValueError("an answer can only be stored once verification supports it")


@dataclass(frozen=True, slots=True)
class CalculationStep:
    description: str
    amount: Decimal


@dataclass(frozen=True, slots=True)
class TaxCalculation:
    calculation_id: UUID
    user_id: UUID
    rule_id: str
    tax_year: int
    input_values: Mapping[str, str]
    status: RunStatus
    requested_at: datetime
    rule_version: str | None = None
    effective_date: date | None = None
    result: Decimal | None = None
    balance: Decimal | None = None
    steps: tuple[CalculationStep, ...] = ()
    outcome: CalculationOutcome | None = None
    explanation_text: str | None = None
    escalation_payload: Mapping[str, Any] | None = None
    citations: tuple[UUID, ...] = ()
    completed_at: datetime | None = None
    failure_reason: str | None = None

    @property
    def is_finished(self) -> bool:
        return self.status in FINISHED

    def started(self) -> TaxCalculation:
        if self.is_finished:
            raise InvalidRunStateError("calculation already finished")
        return replace(self, status=RunStatus.RUNNING)

    def completed(self, now: datetime, result: CalculationResult) -> TaxCalculation:
        if self.is_finished:
            raise InvalidRunStateError("calculation already finished")
        return replace(
            self,
            status=RunStatus.COMPLETED,
            completed_at=now,
            rule_version=result.rule_version,
            effective_date=result.effective_date,
            result=result.result,
            balance=result.balance,
            steps=result.steps,
            outcome=result.outcome,
            explanation_text=result.explanation_text,
            escalation_payload=result.escalation_payload,
            citations=result.citations,
        )

    def failed(self, now: datetime, reason: str) -> TaxCalculation:
        return replace(self, status=RunStatus.FAILED, completed_at=now, failure_reason=reason)


@dataclass(frozen=True, slots=True)
class CalculationResult:
    outcome: CalculationOutcome
    effective_date: date
    rule_version: str | None = None
    result: Decimal | None = None
    balance: Decimal | None = None
    steps: tuple[CalculationStep, ...] = ()
    explanation_text: str | None = None
    escalation_payload: Mapping[str, Any] | None = None
    citations: tuple[UUID, ...] = ()

    def __post_init__(self) -> None:
        if self.explanation_text is not None and self.outcome is not CalculationOutcome.CALCULATED:
            raise ValueError("an explanation can only be stored once verification supports it")


@dataclass(frozen=True, slots=True)
class VerificationResult:
    result_id: UUID
    support_status: SupportStatus
    verification_notes: str
    verified_at: datetime
    query_id: UUID | None = None
    calculation_id: UUID | None = None

    def __post_init__(self) -> None:
        if (self.query_id is None) == (self.calculation_id is None):
            raise ValueError("a verification result belongs to exactly one subject")


@dataclass(frozen=True, slots=True)
class Conversation:
    conversation_id: UUID
    user_id: UUID
    created_at: datetime
    last_activity_at: datetime
    title: str | None = None

    def touched(self, now: datetime) -> Conversation:
        return replace(self, last_activity_at=max(now, self.last_activity_at))

    def renamed(self, title: str) -> Conversation:
        return replace(self, title=title)


@dataclass(frozen=True, slots=True)
class ConversationItem:
    item_id: UUID
    conversation_id: UUID
    kind: ConversationItemKind
    subject_id: UUID
    created_at: datetime
