"""In-memory ITaxRepository."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from uuid import UUID

from finbot.domain.models.tax import (
    Conversation,
    ConversationItem,
    TaxCalculation,
    TaxQuery,
    VerificationResult,
)


@dataclass
class TaxState:
    queries: dict[UUID, TaxQuery] = field(default_factory=dict)
    calculations: dict[UUID, TaxCalculation] = field(default_factory=dict)
    verifications: list[VerificationResult] = field(default_factory=list)
    conversations: dict[UUID, Conversation] = field(default_factory=dict)
    items: list[ConversationItem] = field(default_factory=list)

    def copy(self) -> TaxState:
        return TaxState(
            dict(self.queries),
            dict(self.calculations),
            list(self.verifications),
            dict(self.conversations),
            list(self.items),
        )


class InMemoryTaxRepository:
    def __init__(self, state: TaxState) -> None:
        self._state = state

    async def add_query(self, query: TaxQuery) -> None:
        self._state.queries[query.query_id] = query

    async def get_query(self, query_id: UUID, *, for_update: bool = False) -> TaxQuery | None:
        return self._state.queries.get(query_id)

    async def save_query(self, query: TaxQuery) -> None:
        if query.query_id not in self._state.queries:
            raise LookupError("tax query to save does not exist")
        self._state.queries[query.query_id] = query

    async def list_queries(
        self, user_id: UUID, *, conversation_id: UUID | None = None, limit: int = 50
    ) -> Sequence[TaxQuery]:
        found = [
            q
            for q in self._state.queries.values()
            if q.user_id == user_id and conversation_id in (None, q.conversation_id)
        ]
        return sorted(found, key=lambda q: q.asked_at, reverse=True)[:limit]

    async def add_conversation(self, conversation: Conversation) -> None:
        self._state.conversations[conversation.conversation_id] = conversation

    async def get_conversation(
        self, conversation_id: UUID, *, for_update: bool = False
    ) -> Conversation | None:
        return self._state.conversations.get(conversation_id)

    async def save_conversation(self, conversation: Conversation) -> None:
        self._state.conversations[conversation.conversation_id] = conversation

    async def delete_conversation(self, conversation_id: UUID) -> None:
        self._state.conversations.pop(conversation_id, None)
        self._state.queries = {
            k: q for k, q in self._state.queries.items() if q.conversation_id != conversation_id
        }
        self._state.items = [i for i in self._state.items if i.conversation_id != conversation_id]

    async def list_conversations(self, user_id: UUID, *, limit: int = 50) -> Sequence[Conversation]:
        found = [c for c in self._state.conversations.values() if c.user_id == user_id]
        return sorted(found, key=lambda c: c.last_activity_at, reverse=True)[:limit]

    async def add_item(self, item: ConversationItem) -> None:
        if not any(
            (i.conversation_id, i.kind, i.subject_id)
            == (item.conversation_id, item.kind, item.subject_id)
            for i in self._state.items
        ):
            self._state.items.append(item)

    async def remove_item(self, conversation_id: UUID, item_id: UUID) -> bool:
        before = len(self._state.items)
        self._state.items[:] = [
            i
            for i in self._state.items
            if (i.conversation_id, i.item_id) != (conversation_id, item_id)
        ]
        return len(self._state.items) < before

    async def list_items(self, conversation_id: UUID) -> Sequence[ConversationItem]:
        found = [i for i in self._state.items if i.conversation_id == conversation_id]
        return sorted(found, key=lambda i: i.created_at)

    async def list_items_for_user(self, user_id: UUID) -> Sequence[ConversationItem]:
        mine = {c for c, conv in self._state.conversations.items() if conv.user_id == user_id}
        return sorted(
            (i for i in self._state.items if i.conversation_id in mine), key=lambda i: i.created_at
        )

    async def add_calculation(self, calculation: TaxCalculation) -> None:
        self._state.calculations[calculation.calculation_id] = calculation

    async def get_calculation(
        self, calculation_id: UUID, *, for_update: bool = False
    ) -> TaxCalculation | None:
        return self._state.calculations.get(calculation_id)

    async def save_calculation(self, calculation: TaxCalculation) -> None:
        if calculation.calculation_id not in self._state.calculations:
            raise LookupError("tax calculation to save does not exist")
        self._state.calculations[calculation.calculation_id] = calculation

    async def list_calculations(
        self, user_id: UUID, *, limit: int = 50
    ) -> Sequence[TaxCalculation]:
        found = [c for c in self._state.calculations.values() if c.user_id == user_id]
        return sorted(found, key=lambda c: c.requested_at, reverse=True)[:limit]

    async def add_verification(self, result: VerificationResult) -> None:
        self._state.verifications.append(result)

    async def count_for_user(self, user_id: UUID) -> tuple[int, int]:
        return (
            sum(q.user_id == user_id for q in self._state.queries.values()),
            sum(c.user_id == user_id for c in self._state.calculations.values()),
        )

    async def delete_for_user(self, user_id: UUID) -> tuple[int, int]:
        queries = [i for i, q in self._state.queries.items() if q.user_id == user_id]
        calculations = [i for i, c in self._state.calculations.items() if c.user_id == user_id]
        for i in queries:
            del self._state.queries[i]
        for i in calculations:
            del self._state.calculations[i]
        conversations = [i for i, c in self._state.conversations.items() if c.user_id == user_id]
        for i in conversations:
            del self._state.conversations[i]
        self._state.items = [i for i in self._state.items if i.conversation_id not in conversations]
        gone = set(queries) | set(calculations)
        self._state.verifications = [
            v for v in self._state.verifications if (v.query_id or v.calculation_id) not in gone
        ]
        return len(queries), len(calculations)
