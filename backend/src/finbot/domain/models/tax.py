"""Tax questions, tax calculations and their verification results (UC-10, UC-11; SRS Fig 4.14).

A question is stored masked: the PII masker runs before anything else sees it
(UC-10 step 2), and only the masked text is kept, so no identifier a user
types into a question is ever written to the database.

``support_status`` and ``outcome`` are two fields because they are two facts
(UC-10 post-condition 2): the verdict on a drafted answer, and what the user
actually received. A question can be out of scope without any draft at all.
A calculation's figure comes only from the rule; its explanation is shown
only when verification supports it (R2, R3).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from finbot.domain.enums import (
    CalculationOutcome,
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


def checked_question(text: str) -> str:
    """A question worth asking: not blank, not a pasted document."""
    stripped = text.strip()
    if not stripped:
        raise FieldValidationError("question", ["required"])
    if len(stripped) > MAX_QUESTION_LENGTH:
        raise FieldValidationError("question", ["too_long"])
    return stripped


@dataclass(frozen=True, slots=True)
class TaxQuery:
    """One question and, once processed, what the user received."""

    query_id: UUID
    user_id: UUID
    conversation_id: UUID
    question_text: str
    status: RunStatus
    asked_at: datetime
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
    citations: tuple[UUID, ...] = ()
    completed_at: datetime | None = None
    failure_reason: str | None = None

    @property
    def is_finished(self) -> bool:
        """Completed or failed; the client stops polling."""
        return self.status in FINISHED

    def started(self) -> TaxQuery:
        """A worker picked it up."""
        if self.is_finished:
            raise InvalidRunStateError("question already answered")
        return replace(self, status=RunStatus.RUNNING)

    def completed(self, now: datetime, result: QueryResult) -> TaxQuery:
        """Store what the user receives."""
        if self.is_finished:
            raise InvalidRunStateError("question already answered")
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
            citations=result.citations,
        )

    def failed(self, now: datetime, reason: str) -> TaxQuery:
        """Given up; the reason is a stable code the client shows."""
        return replace(self, status=RunStatus.FAILED, completed_at=now, failure_reason=reason)


@dataclass(frozen=True, slots=True)
class QueryResult:
    """Everything the question pipeline decides, applied to the question in one step."""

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
    citations: tuple[UUID, ...] = ()


@dataclass(frozen=True, slots=True)
class CalculationStep:
    """One line of a rule's working."""

    description: str
    amount: Decimal


@dataclass(frozen=True, slots=True)
class TaxCalculation:
    """One request to run a rule, and, once processed, its result."""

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
        """Completed or failed; the client stops polling."""
        return self.status in FINISHED

    def started(self) -> TaxCalculation:
        """A worker picked it up."""
        if self.is_finished:
            raise InvalidRunStateError("calculation already finished")
        return replace(self, status=RunStatus.RUNNING)

    def completed(self, now: datetime, result: CalculationResult) -> TaxCalculation:
        """Store the rule's result and what accompanies it."""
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
        """Given up; the reason is a stable code the client shows."""
        return replace(self, status=RunStatus.FAILED, completed_at=now, failure_reason=reason)


@dataclass(frozen=True, slots=True)
class CalculationResult:
    """Everything the calculation pipeline decides, applied in one step."""

    outcome: CalculationOutcome
    effective_date: date
    rule_version: str | None = None
    result: Decimal | None = None
    balance: Decimal | None = None
    steps: tuple[CalculationStep, ...] = ()
    explanation_text: str | None = None
    escalation_payload: Mapping[str, Any] | None = None
    citations: tuple[UUID, ...] = ()


@dataclass(frozen=True, slots=True)
class VerificationResult:
    """One Chain-of-Verification verdict, on exactly one question or one calculation."""

    result_id: UUID
    support_status: SupportStatus
    verification_notes: str
    verified_at: datetime
    query_id: UUID | None = None
    calculation_id: UUID | None = None

    def __post_init__(self) -> None:
        """The database enforces this too: a verdict is about one subject."""
        if (self.query_id is None) == (self.calculation_id is None):
            raise ValueError("a verification result belongs to exactly one subject")
