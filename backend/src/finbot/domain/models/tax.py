"""Tax questions, tax calculations and their verification results (UC-10, UC-11; SRS Fig 4.14).

A question is kept masked: the PII masker runs before anything else sees it
(UC-10 step 2). The masker runs in the worker, with the other local models, so
until it has run the question is held only sealed - encrypted under its own
data key, like an uploaded document - and masking replaces the sealed copy
with the masked text and destroys the key. No identifier a user types into a
question is ever stored readable, and none outlives the masking step.

``support_status`` and ``outcome`` are two fields because they are two facts
(UC-10 post-condition 2): the verdict on a drafted answer, and what the user
actually received. A question can be out of scope without any draft at all.
A calculation's figure comes only from the rule; its explanation is shown
only when verification supports it (R2, R3).
"""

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
    """Encryption context binding a sealed question to its query."""
    return f"tax-query:{query_id}:question".encode()


def checked_question(text: str) -> str:
    """A question worth asking: not blank, not a pasted document."""
    stripped = text.strip()
    # Invisible characters alone (zero-width spaces, direction marks) are blank too.
    if not "".join(c for c in stripped if unicodedata.category(c) != "Cf").strip():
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
    # The masked question; None until the masker has run.
    question_text: str | None
    status: RunStatus
    asked_at: datetime
    # The raw question, encrypted, and its wrapped key: held only until masking.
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
    # UC-10 A1.2: the question asks for a figure, so the calculation is offered.
    wants_calculation: bool = False
    # The masked question as FinBot reasoned on it, in English.
    question_english: str | None = None
    citations: tuple[UUID, ...] = ()
    completed_at: datetime | None = None
    failure_reason: str | None = None

    @property
    def is_finished(self) -> bool:
        """Completed or failed; the client stops polling."""
        return self.status in FINISHED

    @property
    def is_masked(self) -> bool:
        """The masker has run; only the masked text remains."""
        return self.question_text is not None

    def started(self) -> TaxQuery:
        """A worker picked it up."""
        if self.is_finished:
            raise InvalidRunStateError("question already answered")
        return replace(self, status=RunStatus.RUNNING)

    def masked(self, text: str) -> TaxQuery:
        """Keep the masked question; the sealed one and its key are destroyed."""
        if self.is_finished or self.is_masked:
            raise InvalidRunStateError("question already masked")
        return replace(self, question_text=text, sealed_question=None, wrapped_key=None)

    def completed(self, now: datetime, result: QueryResult) -> TaxQuery:
        """Store what the user receives; only a masked question can be answered."""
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
        )

    def failed(self, now: datetime, reason: str) -> TaxQuery:
        """Given up; the reason is a stable code the client shows. A sealed question goes too."""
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
    wants_calculation: bool = False
    question_english: str | None = None
    # What the user is shown, in order: an answer's citations, or the evidence found
    # when no answer could be given (E2.4, A2.6). ``outcome`` says which.
    citations: tuple[UUID, ...] = ()

    def __post_init__(self) -> None:
        """R3, enforced where results are made: generated text needs a SUPPORTED verdict.

        The one exception is a general reply to a message that is not about tax law,
        which is labelled as such and never cites or claims any law.
        """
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

    def __post_init__(self) -> None:
        """R3: an explanation is kept only with a verified (CALCULATED) result."""
        if self.explanation_text is not None and self.outcome is not CalculationOutcome.CALCULATED:
            raise ValueError("an explanation can only be stored once verification supports it")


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


@dataclass(frozen=True, slots=True)
class Conversation:
    """One chat (UC-10 A3.8): its questions, plus the work its chat box started.

    A conversation exists before its first question, so a chat can begin with
    an uploaded document. ``last_activity_at`` orders the history: it moves
    whenever a question is asked or an item is added.
    """

    conversation_id: UUID
    user_id: UUID
    created_at: datetime
    last_activity_at: datetime
    # Set when the user renames the chat; otherwise it is titled by its first question.
    title: str | None = None

    def touched(self, now: datetime) -> Conversation:
        """The same conversation, active now."""
        return replace(self, last_activity_at=max(now, self.last_activity_at))

    def renamed(self, title: str) -> Conversation:
        """The same conversation under the user's own title."""
        return replace(self, title=title)


@dataclass(frozen=True, slots=True)
class ConversationItem:
    """A document, import, reconciliation run or calculation shown in a chat."""

    item_id: UUID
    conversation_id: UUID
    kind: ConversationItemKind
    subject_id: UUID
    created_at: datetime
