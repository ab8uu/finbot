"""Conversations for the chat-first interface: start one, list them, link work to them.

Everything is done from one chat box: a chat may begin with an uploaded
document rather than a question, and the documents, imports, reconciliation
runs and calculations started there are shown in it again when it is
reopened, on any device. A subject is linked only if it is the user's own;
a chat never shows anyone else's work.

A conversation is titled by its first question, as masked (the unmasked
text never leaves its sealed form), or by the first thing done in it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

from finbot.domain.enums import ConversationItemKind
from finbot.domain.exceptions import FieldValidationError, TaxQueryNotFoundError
from finbot.domain.models.tax import Conversation, ConversationItem
from finbot.interfaces.clock import IClock
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork, UnitOfWorkFactory

TITLE_LENGTH = 60
MAX_TITLE_LENGTH = 80
NEW_CHAT_TITLE = "New chat"
ITEM_TITLES = {
    ConversationItemKind.DOCUMENT: "Document review",
    ConversationItemKind.TRANSACTION_IMPORT: "Bank records import",
    ConversationItemKind.RECONCILIATION_RUN: "Reconciliation",
    ConversationItemKind.TAX_CALCULATION: "Tax calculation",
}


@dataclass(frozen=True, slots=True)
class ConversationSummary:
    """One line of the history."""

    conversation_id: UUID
    title: str
    last_activity_at: datetime


class ConversationService:
    """Everything is injected; this class reads no configuration."""

    def __init__(self, *, unit_of_work: UnitOfWorkFactory, clock: IClock) -> None:
        """Collaborators come from the composition root."""
        self._unit_of_work = unit_of_work
        self._clock = clock

    async def start(self, user_id: UUID) -> Conversation:
        """A new, empty conversation: a chat that begins with an upload, not a question."""
        now = self._clock.now()
        conversation = Conversation(uuid4(), user_id, now, now)
        async with self._unit_of_work() as unit:
            await unit.tax.add_conversation(conversation)
            await unit.commit()
        return conversation

    async def history(self, user_id: UUID) -> Sequence[ConversationSummary]:
        """The user's conversations, most recently active first, each with its title."""
        async with self._unit_of_work() as unit:
            conversations = await unit.tax.list_conversations(user_id)
            questions = await unit.tax.list_queries(user_id, limit=500)
            items = await unit.tax.list_items_for_user(user_id)
        first_question: dict[UUID, str] = {}
        for query in sorted(questions, key=lambda q: q.asked_at):
            if query.question_text and query.conversation_id not in first_question:
                first_question[query.conversation_id] = query.question_text
        first_item: dict[UUID, ConversationItemKind] = {}
        for item in items:
            first_item.setdefault(item.conversation_id, item.kind)
        return [
            ConversationSummary(
                conversation.conversation_id,
                conversation.title
                or _title(
                    first_question.get(conversation.conversation_id),
                    first_item.get(conversation.conversation_id),
                ),
                conversation.last_activity_at,
            )
            for conversation in conversations
        ]

    async def rename(self, user_id: UUID, conversation_id: UUID, title: str) -> ConversationSummary:
        """Give a chat the user's own title; blank or overlong titles are refused."""
        cleaned = " ".join(title.split())
        if not cleaned:
            raise FieldValidationError("title", ["blank"])
        if len(cleaned) > MAX_TITLE_LENGTH:
            raise FieldValidationError("title", ["too_long"])
        async with self._unit_of_work() as unit:
            conversation = await _owned(unit, user_id, conversation_id, for_update=True)
            renamed = conversation.renamed(cleaned)
            await unit.tax.save_conversation(renamed)
            await unit.commit()
        return ConversationSummary(conversation_id, cleaned, renamed.last_activity_at)

    async def delete(self, user_id: UUID, conversation_id: UUID) -> None:
        """Delete a chat and its questions; documents and other work linked to it stay."""
        async with self._unit_of_work() as unit:
            await _owned(unit, user_id, conversation_id, for_update=True)
            await unit.tax.delete_conversation(conversation_id)
            await unit.commit()

    async def items(self, user_id: UUID, conversation_id: UUID) -> Sequence[ConversationItem]:
        """What was done in a conversation, oldest first."""
        async with self._unit_of_work() as unit:
            await _owned(unit, user_id, conversation_id)
            return await unit.tax.list_items(conversation_id)

    async def link(
        self, user_id: UUID, conversation_id: UUID, kind: ConversationItemKind, subject_id: UUID
    ) -> ConversationItem:
        """Show the user's own document, import, run or calculation in a conversation."""
        now = self._clock.now()
        item = ConversationItem(uuid4(), conversation_id, kind, subject_id, now)
        async with self._unit_of_work() as unit:
            conversation = await _owned(unit, user_id, conversation_id, for_update=True)
            if not await _subject_is_users(unit, user_id, kind, subject_id):
                raise FieldValidationError("subject_id", ["unknown_subject"])
            await unit.tax.add_item(item)
            await unit.tax.save_conversation(conversation.touched(now))
            await unit.commit()
        return item

    async def unlink(self, user_id: UUID, conversation_id: UUID, item_id: UUID) -> None:
        """Take an item out of a chat; the document or other work stays in the account."""
        async with self._unit_of_work() as unit:
            await _owned(unit, user_id, conversation_id, for_update=True)
            if not await unit.tax.remove_item(conversation_id, item_id):
                raise TaxQueryNotFoundError("no such item in this conversation")
            await unit.commit()


async def _owned(
    unit: IUnitOfWork, user_id: UUID, conversation_id: UUID, *, for_update: bool = False
) -> Conversation:
    found = await unit.tax.get_conversation(conversation_id, for_update=for_update)
    if found is None or found.user_id != user_id:
        raise TaxQueryNotFoundError("no such conversation for this user")
    return found


async def _subject_is_users(
    unit: IUnitOfWork, user_id: UUID, kind: ConversationItemKind, subject_id: UUID
) -> bool:
    match kind:
        case ConversationItemKind.DOCUMENT:
            document = await unit.documents.get(subject_id)
            return document is not None and document.user_id == user_id
        case ConversationItemKind.TRANSACTION_IMPORT:
            found = await unit.transactions.get_import(subject_id)
            return found is not None and found.user_id == user_id
        case ConversationItemKind.RECONCILIATION_RUN:
            run = await unit.reconciliation.get_run(subject_id)
            return run is not None and run.user_id == user_id
        case ConversationItemKind.TAX_CALCULATION:
            calculation = await unit.tax.get_calculation(subject_id)
            return calculation is not None and calculation.user_id == user_id


def _title(question: str | None, first_item: ConversationItemKind | None) -> str:
    if question:
        text = " ".join(question.split())
        return text if len(text) <= TITLE_LENGTH else f"{text[:TITLE_LENGTH].rstrip()}…"
    return ITEM_TITLES[first_item] if first_item is not None else NEW_CHAT_TITLE
