from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Protocol
from uuid import UUID

from finbot.domain.models.knowledge_base import ProvisionVersion, Topic
from finbot.interfaces.embedding_service import Vector


class VectorIndexUnavailableError(Exception): ...


@dataclass(frozen=True, slots=True)
class EvidenceChunk:
    version: ProvisionVersion
    score: float


@dataclass(frozen=True, slots=True)
class TopicMatch:
    topic_id: str
    score: float


class IVectorQuery(Protocol):
    async def search(
        self,
        vector: Vector,
        *,
        top_k: int,
        effective_date: date | None,
        knowledge_base: UUID,
    ) -> list[EvidenceChunk]: ...

    async def search_topics(
        self, vector: Vector, *, top_k: int, knowledge_base: UUID
    ) -> list[TopicMatch]: ...

    async def similarities(
        self, vector: Vector, version_ids: Sequence[str], *, knowledge_base: UUID
    ) -> dict[str, float]: ...


class IVectorIndexWriter(Protocol):
    async def create(self, knowledge_base: UUID, dimension: int) -> None: ...

    async def add_versions(
        self, knowledge_base: UUID, entries: Sequence[tuple[ProvisionVersion, Vector]]
    ) -> None: ...

    async def add_topics(
        self, knowledge_base: UUID, entries: Sequence[tuple[Topic, Vector]]
    ) -> None: ...

    async def count(self, knowledge_base: UUID) -> int: ...

    async def drop(self, knowledge_base: UUID) -> None: ...
