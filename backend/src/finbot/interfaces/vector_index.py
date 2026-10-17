"""Contract for the vector index of provision versions and topics (brief section 8).

Each knowledge-base version has its own index, written once when it is
published and read by every retrieval after. Provision versions carry their
in-force dates, so a search can be limited to the law on one date even when
the graph is down (UC-12 E3.4). Topics are indexed alongside them: they are
the high-level keys a question can match when no single provision does.

Only masked text is ever embedded, so the index never holds an identifier.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Protocol
from uuid import UUID

from finbot.domain.models.knowledge_base import ProvisionVersion, Topic
from finbot.interfaces.embedding_service import Vector


class VectorIndexUnavailableError(Exception):
    """The vector index cannot be reached, or holds no index for this knowledge base."""


@dataclass(frozen=True, slots=True)
class EvidenceChunk:
    """A provision version and how close it is to the query (cosine similarity)."""

    version: ProvisionVersion
    score: float


@dataclass(frozen=True, slots=True)
class TopicMatch:
    """A topic and how close it is to the query (cosine similarity)."""

    topic_id: str
    score: float


class IVectorQuery(Protocol):
    """Read side, used by every retrieval."""

    async def search(
        self,
        vector: Vector,
        *,
        top_k: int,
        effective_date: date | None,
        knowledge_base: UUID,
    ) -> list[EvidenceChunk]:
        """The closest versions in force on ``effective_date``, best first.

        ``None`` searches every version regardless of date. Only the plain
        retrieval baseline does that, to measure what version-awareness adds.
        """
        ...

    async def search_topics(
        self, vector: Vector, *, top_k: int, knowledge_base: UUID
    ) -> list[TopicMatch]:
        """The closest topics, best first."""
        ...

    async def similarities(
        self, vector: Vector, version_ids: Sequence[str], *, knowledge_base: UUID
    ) -> dict[str, float]:
        """How close each named version is to the query; unknown ids are left out."""
        ...


class IVectorIndexWriter(Protocol):
    """Write side, used only when a knowledge-base version is published."""

    async def create(self, knowledge_base: UUID, dimension: int) -> None:
        """An empty index for this version, replacing any partial one."""
        ...

    async def add_versions(
        self, knowledge_base: UUID, entries: Sequence[tuple[ProvisionVersion, Vector]]
    ) -> None:
        """Index provision versions with their vectors."""
        ...

    async def add_topics(
        self, knowledge_base: UUID, entries: Sequence[tuple[Topic, Vector]]
    ) -> None:
        """Index topics with their vectors."""
        ...

    async def count(self, knowledge_base: UUID) -> int:
        """Entries held for this version; 0 when it has no index."""
        ...

    async def drop(self, knowledge_base: UUID) -> None:
        """Remove this version's index, if it has one."""
        ...
