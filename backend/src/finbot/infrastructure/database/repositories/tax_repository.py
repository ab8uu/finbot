"""ITaxRepository over PostgreSQL."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from finbot.domain.models.tax import (
    CalculationStep,
    Conversation,
    ConversationItem,
    TaxCalculation,
    TaxQuery,
    VerificationResult,
)
from finbot.infrastructure.database.tables import tax as tables


class SqlTaxRepository:
    """Tax questions, calculations, citations and verification results."""

    def __init__(self, session: AsyncSession) -> None:
        """Operates inside the unit of work's session and transaction."""
        self._session = session

    async def add_query(self, query: TaxQuery) -> None:
        """Insert the question and its citations."""
        row = tables.TaxQuery(query_id=query.query_id)
        _copy_query(query, row)
        self._session.add(row)
        await self._session.flush()
        await self._replace_citations(
            tables.QueryCitation, "query_id", query.query_id, query.citations
        )

    async def get_query(self, query_id: UUID, *, for_update: bool = False) -> TaxQuery | None:
        """One question, optionally locked."""
        statement = select(tables.TaxQuery).where(tables.TaxQuery.query_id == query_id)
        if for_update:
            statement = statement.with_for_update()
        row = (await self._session.execute(statement)).scalar_one_or_none()
        if row is None:
            return None
        return _to_query(row, await self._citations(tables.QueryCitation, "query_id", query_id))

    async def save_query(self, query: TaxQuery) -> None:
        """Update the row and replace its citations."""
        row = await self._session.get(tables.TaxQuery, query.query_id)
        if row is None:
            raise LookupError("tax query to save does not exist")
        _copy_query(query, row)
        await self._session.flush()
        await self._replace_citations(
            tables.QueryCitation, "query_id", query.query_id, query.citations
        )

    async def list_queries(
        self, user_id: UUID, *, conversation_id: UUID | None = None, limit: int = 50
    ) -> Sequence[TaxQuery]:
        """Newest first."""
        statement = select(tables.TaxQuery).where(tables.TaxQuery.user_id == user_id)
        if conversation_id is not None:
            statement = statement.where(tables.TaxQuery.conversation_id == conversation_id)
        statement = statement.order_by(tables.TaxQuery.asked_at.desc()).limit(limit)
        rows = list((await self._session.execute(statement)).scalars())
        cited = await self._citations_for(
            tables.QueryCitation, "query_id", [r.query_id for r in rows]
        )
        return [_to_query(row, cited.get(row.query_id, ())) for row in rows]

    async def add_calculation(self, calculation: TaxCalculation) -> None:
        """Insert the calculation and its citations."""
        row = tables.TaxCalculation(calculation_id=calculation.calculation_id)
        _copy_calculation(calculation, row)
        self._session.add(row)
        await self._session.flush()
        await self._replace_citations(
            tables.CalculationCitation,
            "calculation_id",
            calculation.calculation_id,
            calculation.citations,
        )

    async def get_calculation(
        self, calculation_id: UUID, *, for_update: bool = False
    ) -> TaxCalculation | None:
        """One calculation, optionally locked."""
        statement = select(tables.TaxCalculation).where(
            tables.TaxCalculation.calculation_id == calculation_id
        )
        if for_update:
            statement = statement.with_for_update()
        row = (await self._session.execute(statement)).scalar_one_or_none()
        if row is None:
            return None
        cited = await self._citations(tables.CalculationCitation, "calculation_id", calculation_id)
        return _to_calculation(row, cited)

    async def save_calculation(self, calculation: TaxCalculation) -> None:
        """Update the row and replace its citations."""
        row = await self._session.get(tables.TaxCalculation, calculation.calculation_id)
        if row is None:
            raise LookupError("tax calculation to save does not exist")
        _copy_calculation(calculation, row)
        await self._session.flush()
        await self._replace_citations(
            tables.CalculationCitation,
            "calculation_id",
            calculation.calculation_id,
            calculation.citations,
        )

    async def list_calculations(
        self, user_id: UUID, *, limit: int = 50
    ) -> Sequence[TaxCalculation]:
        """Newest first."""
        statement = (
            select(tables.TaxCalculation)
            .where(tables.TaxCalculation.user_id == user_id)
            .order_by(tables.TaxCalculation.requested_at.desc())
            .limit(limit)
        )
        rows = list((await self._session.execute(statement)).scalars())
        cited = await self._citations_for(
            tables.CalculationCitation, "calculation_id", [r.calculation_id for r in rows]
        )
        return [_to_calculation(row, cited.get(row.calculation_id, ())) for row in rows]

    async def add_verification(self, result: VerificationResult) -> None:
        """Insert one verdict."""
        self._session.add(
            tables.VerificationResult(
                result_id=result.result_id,
                query_id=result.query_id,
                calculation_id=result.calculation_id,
                support_status=result.support_status,
                verification_notes=result.verification_notes,
                verified_at=result.verified_at,
            )
        )
        await self._session.flush()

    async def add_conversation(self, conversation: Conversation) -> None:
        """Record a new conversation."""
        self._session.add(
            tables.Conversation(
                conversation_id=conversation.conversation_id,
                user_id=conversation.user_id,
                created_at=conversation.created_at,
                last_activity_at=conversation.last_activity_at,
                title=conversation.title,
            )
        )
        await self._session.flush()

    async def get_conversation(
        self, conversation_id: UUID, *, for_update: bool = False
    ) -> Conversation | None:
        """One conversation, or None."""
        statement = select(tables.Conversation).where(
            tables.Conversation.conversation_id == conversation_id
        )
        if for_update:
            statement = statement.with_for_update()
        row = (await self._session.execute(statement)).scalar_one_or_none()
        return _to_conversation(row) if row is not None else None

    async def save_conversation(self, conversation: Conversation) -> None:
        """Persist a conversation's last activity and title."""
        row = await self._session.get(tables.Conversation, conversation.conversation_id)
        if row is None:
            raise LookupError("conversation to save does not exist")
        row.last_activity_at = conversation.last_activity_at
        row.title = conversation.title
        await self._session.flush()

    async def delete_conversation(self, conversation_id: UUID) -> None:
        """Its questions and items go with it (ON DELETE CASCADE); linked work stays."""
        await self._session.execute(
            delete(tables.Conversation).where(
                tables.Conversation.conversation_id == conversation_id
            )
        )

    async def list_conversations(self, user_id: UUID, *, limit: int = 50) -> Sequence[Conversation]:
        """The user's conversations, most recently active first."""
        statement = (
            select(tables.Conversation)
            .where(tables.Conversation.user_id == user_id)
            .order_by(tables.Conversation.last_activity_at.desc())
            .limit(limit)
        )
        return [_to_conversation(row) for row in (await self._session.execute(statement)).scalars()]

    async def add_item(self, item: ConversationItem) -> None:
        """Link work to a conversation; linking the same subject twice changes nothing."""
        await self._session.execute(
            insert(tables.ConversationItem)
            .values(
                item_id=item.item_id,
                conversation_id=item.conversation_id,
                kind=item.kind,
                subject_id=item.subject_id,
                created_at=item.created_at,
            )
            .on_conflict_do_nothing(constraint="one_link_per_subject")
        )

    async def remove_item(self, conversation_id: UUID, item_id: UUID) -> bool:
        """Unlink one item from a conversation; the work itself stays. False if absent."""
        result = await self._session.execute(
            delete(tables.ConversationItem).where(
                tables.ConversationItem.conversation_id == conversation_id,
                tables.ConversationItem.item_id == item_id,
            )
        )
        return bool(getattr(result, "rowcount", 0))

    async def list_items(self, conversation_id: UUID) -> Sequence[ConversationItem]:
        """A conversation's items, oldest first."""
        statement = (
            select(tables.ConversationItem)
            .where(tables.ConversationItem.conversation_id == conversation_id)
            .order_by(tables.ConversationItem.created_at)
        )
        return [_to_item(row) for row in (await self._session.execute(statement)).scalars()]

    async def list_items_for_user(self, user_id: UUID) -> Sequence[ConversationItem]:
        """Every item in the user's conversations, oldest first."""
        statement = (
            select(tables.ConversationItem)
            .join(tables.Conversation)
            .where(tables.Conversation.user_id == user_id)
            .order_by(tables.ConversationItem.created_at)
        )
        return [_to_item(row) for row in (await self._session.execute(statement)).scalars()]

    async def count_for_user(self, user_id: UUID) -> tuple[int, int]:
        """Questions and calculations, counted."""
        return (
            await self._count(tables.TaxQuery, user_id),
            await self._count(tables.TaxCalculation, user_id),
        )

    async def delete_for_user(self, user_id: UUID) -> tuple[int, int]:
        """Citations and verification results go with their subjects (ON DELETE CASCADE)."""
        queries = await self._count(tables.TaxQuery, user_id)
        calculations = await self._count(tables.TaxCalculation, user_id)
        await self._session.execute(
            delete(tables.TaxQuery).where(tables.TaxQuery.user_id == user_id)
        )
        await self._session.execute(
            delete(tables.TaxCalculation).where(tables.TaxCalculation.user_id == user_id)
        )
        # Items go with their conversations (ON DELETE CASCADE).
        await self._session.execute(
            delete(tables.Conversation).where(tables.Conversation.user_id == user_id)
        )
        return queries, calculations

    async def _count(self, table: type[Any], user_id: UUID) -> int:
        statement = select(func.count()).select_from(table).where(table.user_id == user_id)
        return int((await self._session.execute(statement)).scalar_one())

    async def _replace_citations(
        self,
        table: type[Any],
        key: str,
        subject_id: UUID,
        evidence_ids: Sequence[UUID],
    ) -> None:
        await self._session.execute(delete(table).where(getattr(table, key) == subject_id))
        for position, evidence_id in enumerate(evidence_ids):
            self._session.add(
                table(**{key: subject_id, "evidence_id": evidence_id, "position": position})
            )
        await self._session.flush()

    async def _citations(self, table: type[Any], key: str, subject_id: UUID) -> tuple[UUID, ...]:
        return (await self._citations_for(table, key, [subject_id])).get(subject_id, ())

    async def _citations_for(
        self,
        table: type[Any],
        key: str,
        subject_ids: Sequence[UUID],
    ) -> dict[UUID, tuple[UUID, ...]]:
        if not subject_ids:
            return {}
        column = getattr(table, key)
        statement = (
            select(column, table.evidence_id)
            .where(column.in_(subject_ids))
            .order_by(column, table.position)
        )
        found: dict[UUID, list[UUID]] = {}
        for subject_id, evidence_id in (await self._session.execute(statement)).all():
            found.setdefault(subject_id, []).append(evidence_id)
        return {subject_id: tuple(ids) for subject_id, ids in found.items()}


def _copy_query(query: TaxQuery, row: tables.TaxQuery) -> None:
    row.user_id = query.user_id
    row.conversation_id = query.conversation_id
    row.question_text = query.question_text
    row.sealed_question = query.sealed_question
    row.wrapped_question_key = query.wrapped_key
    row.wants_calculation = query.wants_calculation
    row.question_english = query.question_english
    row.answer_text = query.answer_text
    row.language = query.language
    row.tax_year = query.tax_year
    row.confidence = query.confidence
    row.support_status = query.support_status
    row.outcome = query.outcome
    row.effective_date = query.effective_date
    row.effective_date_source = query.effective_date_source
    row.retrieval_mode = query.retrieval_mode
    row.escalation_payload = dict(query.escalation_payload) if query.escalation_payload else None
    row.status = query.status
    row.asked_at = query.asked_at
    row.completed_at = query.completed_at
    row.failure_reason = query.failure_reason


def _to_query(row: tables.TaxQuery, citations: Sequence[UUID]) -> TaxQuery:
    return TaxQuery(
        query_id=row.query_id,
        user_id=row.user_id,
        conversation_id=row.conversation_id,
        question_text=row.question_text,
        status=row.status,
        asked_at=row.asked_at,
        sealed_question=row.sealed_question,
        wrapped_key=row.wrapped_question_key,
        wants_calculation=row.wants_calculation,
        question_english=row.question_english,
        language=row.language,
        tax_year=row.tax_year,
        answer_text=row.answer_text,
        confidence=row.confidence,
        support_status=row.support_status,
        outcome=row.outcome,
        effective_date=row.effective_date,
        effective_date_source=row.effective_date_source,
        retrieval_mode=row.retrieval_mode,
        escalation_payload=row.escalation_payload,
        citations=tuple(citations),
        completed_at=row.completed_at,
        failure_reason=row.failure_reason,
    )


def _copy_calculation(calculation: TaxCalculation, row: tables.TaxCalculation) -> None:
    row.user_id = calculation.user_id
    row.rule_id = calculation.rule_id
    row.rule_version = calculation.rule_version
    row.tax_year = calculation.tax_year
    row.effective_date = calculation.effective_date
    row.input_values = dict(calculation.input_values)
    row.result = calculation.result
    row.balance = calculation.balance
    row.steps = [{"description": s.description, "amount": str(s.amount)} for s in calculation.steps]
    row.outcome = calculation.outcome
    row.explanation_text = calculation.explanation_text
    row.escalation_payload = (
        dict(calculation.escalation_payload) if calculation.escalation_payload else None
    )
    row.status = calculation.status
    row.requested_at = calculation.requested_at
    row.completed_at = calculation.completed_at
    row.failure_reason = calculation.failure_reason


def _to_calculation(row: tables.TaxCalculation, citations: Sequence[UUID]) -> TaxCalculation:
    return TaxCalculation(
        calculation_id=row.calculation_id,
        user_id=row.user_id,
        rule_id=row.rule_id,
        tax_year=row.tax_year,
        input_values=row.input_values,
        status=row.status,
        requested_at=row.requested_at,
        rule_version=row.rule_version,
        effective_date=row.effective_date,
        result=row.result,
        balance=row.balance,
        steps=tuple(CalculationStep(s["description"], Decimal(s["amount"])) for s in row.steps),
        outcome=row.outcome,
        explanation_text=row.explanation_text,
        escalation_payload=row.escalation_payload,
        citations=tuple(citations),
        completed_at=row.completed_at,
        failure_reason=row.failure_reason,
    )


def _to_conversation(row: tables.Conversation) -> Conversation:
    return Conversation(
        conversation_id=row.conversation_id,
        user_id=row.user_id,
        created_at=row.created_at,
        last_activity_at=row.last_activity_at,
        title=row.title,
    )


def _to_item(row: tables.ConversationItem) -> ConversationItem:
    return ConversationItem(
        item_id=row.item_id,
        conversation_id=row.conversation_id,
        kind=row.kind,
        subject_id=row.subject_id,
        created_at=row.created_at,
    )
