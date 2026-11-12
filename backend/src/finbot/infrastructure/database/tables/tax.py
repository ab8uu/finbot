"""Tax questions, calculations, their citations and verification results (SRS Fig 4.14).

``question_text`` holds the masked question only. Until the worker has
masked it, the question exists only sealed (encrypted under its own wrapped
data key), and the CHECKs below guarantee the sealed copy never survives
masking or the end of processing. The two citation tables
record exactly which retrieved provisions an answer or a calculation relied
on (SRS 3.2.4, FR-TAX-05), in the order they were cited, and they cannot
point at evidence that was never stored. ``verification_results`` has two
nullable foreign keys and a CHECK that exactly one is set, so the database
itself guarantees every verdict belongs to one real subject (brief section 7).
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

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
from finbot.infrastructure.database.base import Base, CreatedAtMixin, TimestampsMixin
from finbot.infrastructure.database.tables.reconciliation import run_status_enum

RULE_ID_MAX_LENGTH = 64
FAILURE_REASON_MAX_LENGTH = 64
CONVERSATION_TITLE_LENGTH = 80


def _values_enum(enum_class: type[Any], name: str) -> Enum:
    return Enum(enum_class, name=name, values_callable=lambda members: [m.value for m in members])


query_language_enum = _values_enum(QueryLanguage, "query_language")
support_status_enum = _values_enum(SupportStatus, "support_status")
query_outcome_enum = _values_enum(QueryOutcome, "query_outcome")
effective_date_source_enum = _values_enum(EffectiveDateSource, "effective_date_source")
retrieval_mode_enum = _values_enum(RetrievalMode, "retrieval_mode")
calculation_outcome_enum = _values_enum(CalculationOutcome, "calculation_outcome")


class TaxQuery(TimestampsMixin, Base):
    """One question (UC-10)."""

    __tablename__ = "tax_queries"
    __table_args__ = (
        CheckConstraint(
            "(status = 'COMPLETED') = (outcome IS NOT NULL)", name="completed_has_outcome"
        ),
        CheckConstraint(
            "(status = 'FAILED') = (failure_reason IS NOT NULL)", name="failed_has_reason"
        ),
        CheckConstraint(
            "CASE WHEN outcome = 'GENERAL_REPLY' THEN support_status IS NULL"
            " ELSE answer_text IS NULL OR support_status = 'SUPPORTED' END",
            name="only_verified_answers",
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="confidence_in_range",
        ),
        CheckConstraint(
            "(sealed_question IS NULL) = (wrapped_question_key IS NULL)", name="sealed_with_key"
        ),
        CheckConstraint(
            "sealed_question IS NULL OR question_text IS NULL", name="sealed_until_masked"
        ),
        CheckConstraint(
            "sealed_question IS NULL OR status IN ('QUEUED', 'RUNNING')",
            name="sealed_only_while_pending",
        ),
        CheckConstraint(
            "status <> 'COMPLETED' OR question_text IS NOT NULL", name="answered_when_masked"
        ),
        Index("ix_tax_queries_user_id_asked_at", "user_id", "asked_at"),
        Index("ix_tax_queries_conversation_id", "conversation_id"),
    )

    query_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False
    )
    conversation_id: Mapped[UUID] = mapped_column(
        ForeignKey("conversations.conversation_id", ondelete="CASCADE"), nullable=False
    )
    question_text: Mapped[str | None] = mapped_column(Text)
    sealed_question: Mapped[bytes | None] = mapped_column(LargeBinary)
    wrapped_question_key: Mapped[bytes | None] = mapped_column(LargeBinary)
    wants_calculation: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    question_english: Mapped[str | None] = mapped_column(Text)
    answer_text: Mapped[str | None] = mapped_column(Text)
    language: Mapped[QueryLanguage | None] = mapped_column(query_language_enum)
    tax_year: Mapped[int | None] = mapped_column(Integer)
    confidence: Mapped[float | None] = mapped_column(Float)
    support_status: Mapped[SupportStatus | None] = mapped_column(support_status_enum)
    outcome: Mapped[QueryOutcome | None] = mapped_column(query_outcome_enum)
    effective_date: Mapped[date | None] = mapped_column(Date)
    effective_date_source: Mapped[EffectiveDateSource | None] = mapped_column(
        effective_date_source_enum
    )
    retrieval_mode: Mapped[RetrievalMode | None] = mapped_column(retrieval_mode_enum)
    escalation_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    status: Mapped[RunStatus] = mapped_column(run_status_enum, nullable=False)
    asked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failure_reason: Mapped[str | None] = mapped_column(String(FAILURE_REASON_MAX_LENGTH))


class TaxCalculation(TimestampsMixin, Base):
    """One rule execution request (UC-11). ``rule_version`` and inputs make it reproducible."""

    __tablename__ = "tax_calculations"
    __table_args__ = (
        CheckConstraint(
            "(status = 'COMPLETED') = (outcome IS NOT NULL)", name="completed_has_outcome"
        ),
        CheckConstraint(
            "(status = 'FAILED') = (failure_reason IS NOT NULL)", name="failed_has_reason"
        ),
        CheckConstraint(
            "outcome IS NULL OR outcome = 'DECLINED'"
            " OR (result IS NOT NULL AND rule_version IS NOT NULL)",
            name="calculated_has_result_and_version",
        ),
        CheckConstraint(
            "explanation_text IS NULL OR outcome = 'CALCULATED'", name="only_verified_explanations"
        ),
        Index("ix_tax_calculations_user_id_requested_at", "user_id", "requested_at"),
    )

    calculation_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False
    )
    rule_id: Mapped[str] = mapped_column(String(RULE_ID_MAX_LENGTH), nullable=False)
    rule_version: Mapped[str | None] = mapped_column(String(RULE_ID_MAX_LENGTH))
    tax_year: Mapped[int] = mapped_column(Integer, nullable=False)
    effective_date: Mapped[date | None] = mapped_column(Date)
    input_values: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    result: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    balance: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    steps: Mapped[list[Any]] = mapped_column(JSONB, nullable=False)
    outcome: Mapped[CalculationOutcome | None] = mapped_column(calculation_outcome_enum)
    explanation_text: Mapped[str | None] = mapped_column(Text)
    escalation_payload: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    status: Mapped[RunStatus] = mapped_column(run_status_enum, nullable=False)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failure_reason: Mapped[str | None] = mapped_column(String(FAILURE_REASON_MAX_LENGTH))


class QueryCitation(Base):
    """A provision an answer relied on (FR-TAX-05)."""

    __tablename__ = "query_citations"

    query_id: Mapped[UUID] = mapped_column(
        ForeignKey("tax_queries.query_id", ondelete="CASCADE"), primary_key=True
    )
    evidence_id: Mapped[UUID] = mapped_column(
        ForeignKey("retrieved_evidence.evidence_id", ondelete="RESTRICT"), primary_key=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)


class CalculationCitation(Base):
    """A provision a calculation relied on (FR-TAX-05)."""

    __tablename__ = "calculation_citations"

    calculation_id: Mapped[UUID] = mapped_column(
        ForeignKey("tax_calculations.calculation_id", ondelete="CASCADE"), primary_key=True
    )
    evidence_id: Mapped[UUID] = mapped_column(
        ForeignKey("retrieved_evidence.evidence_id", ondelete="RESTRICT"), primary_key=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)


class VerificationResult(CreatedAtMixin, Base):
    """One verdict, on exactly one question or one calculation."""

    __tablename__ = "verification_results"
    __table_args__ = (
        CheckConstraint("num_nonnulls(query_id, calculation_id) = 1", name="exactly_one_subject"),
    )

    result_id: Mapped[UUID] = mapped_column(primary_key=True)
    query_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("tax_queries.query_id", ondelete="CASCADE"), index=True
    )
    calculation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("tax_calculations.calculation_id", ondelete="CASCADE"), index=True
    )
    support_status: Mapped[SupportStatus] = mapped_column(support_status_enum, nullable=False)
    verification_notes: Mapped[str] = mapped_column(Text, nullable=False)
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


conversation_item_kind_enum = _values_enum(ConversationItemKind, "conversation_item_kind")


class Conversation(Base):
    """A chat: its questions point here, and so do the items its chat box started."""

    __tablename__ = "conversations"
    __table_args__ = (
        Index("ix_conversations_user_id_last_activity_at", "user_id", "last_activity_at"),
    )

    conversation_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    title: Mapped[str | None] = mapped_column(String(CONVERSATION_TITLE_LENGTH), nullable=True)


class ConversationItem(Base):
    """A document, import, run or calculation shown in a chat.

    The subject is referenced by id only: it lives in its own table, and once
    it is discarded or withdrawn the chat shows it as gone.
    """

    __tablename__ = "conversation_items"
    __table_args__ = (
        UniqueConstraint("conversation_id", "kind", "subject_id", name="one_link_per_subject"),
        Index("ix_conversation_items_conversation_id", "conversation_id"),
    )

    item_id: Mapped[UUID] = mapped_column(primary_key=True)
    conversation_id: Mapped[UUID] = mapped_column(
        ForeignKey("conversations.conversation_id", ondelete="CASCADE"), nullable=False
    )
    kind: Mapped[ConversationItemKind] = mapped_column(conversation_item_kind_enum, nullable=False)
    subject_id: Mapped[UUID] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
