"""In-memory vector index and knowledge graph with the real stores' semantics.

Exact cosine search over unit vectors, the same in-force filter on dates and
the same one-hop citation resolution as Qdrant and Neo4j (both proven in
tests/integration/test_knowledge_stores.py). ``fail`` makes a store behave
as if it were down.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date
from uuid import UUID

from finbot.domain.models.knowledge_base import Provision, ProvisionVersion, Topic
from finbot.interfaces.embedding_service import EmbeddingUnavailableError, Vector
from finbot.interfaces.knowledge_graph import CitedVersion, GraphUnavailableError
from finbot.interfaces.vector_index import EvidenceChunk, TopicMatch, VectorIndexUnavailableError


def _cosine(a: Vector, b: Vector) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


class InMemoryVectorIndex:
    def __init__(self) -> None:
        self.versions: dict[UUID, dict[str, tuple[ProvisionVersion, Vector]]] = {}
        self.topics: dict[UUID, dict[str, Vector]] = {}
        self.fail = False
        self.searches: list[date | None] = []

    def _check(self, knowledge_base: UUID) -> None:
        if self.fail or knowledge_base not in self.versions:
            raise VectorIndexUnavailableError("simulated outage")

    async def search(
        self, vector: Vector, *, top_k: int, effective_date: date | None, knowledge_base: UUID
    ) -> list[EvidenceChunk]:
        self._check(knowledge_base)
        self.searches.append(effective_date)
        found = [
            EvidenceChunk(version, _cosine(vector, stored))
            for version, stored in self.versions[knowledge_base].values()
            if effective_date is None or version.in_force_on(effective_date)
        ]
        return sorted(found, key=lambda c: (-c.score, c.version.version_id))[:top_k]

    async def search_topics(
        self, vector: Vector, *, top_k: int, knowledge_base: UUID
    ) -> list[TopicMatch]:
        self._check(knowledge_base)
        found = [
            TopicMatch(topic_id, _cosine(vector, stored))
            for topic_id, stored in self.topics[knowledge_base].items()
        ]
        return sorted(found, key=lambda m: (-m.score, m.topic_id))[:top_k]

    async def similarities(
        self, vector: Vector, version_ids: Sequence[str], *, knowledge_base: UUID
    ) -> dict[str, float]:
        self._check(knowledge_base)
        stored = self.versions[knowledge_base]
        return {i: _cosine(vector, stored[i][1]) for i in version_ids if i in stored}

    async def create(self, knowledge_base: UUID, dimension: int) -> None:
        if self.fail:
            raise VectorIndexUnavailableError("simulated outage")
        self.versions[knowledge_base] = {}
        self.topics[knowledge_base] = {}

    async def add_versions(
        self, knowledge_base: UUID, entries: Sequence[tuple[ProvisionVersion, Vector]]
    ) -> None:
        self._check(knowledge_base)
        for version, vector in entries:
            self.versions[knowledge_base][version.version_id] = (version, vector)

    async def add_topics(
        self, knowledge_base: UUID, entries: Sequence[tuple[Topic, Vector]]
    ) -> None:
        self._check(knowledge_base)
        for topic, vector in entries:
            self.topics[knowledge_base][topic.topic_id] = vector

    async def count(self, knowledge_base: UUID) -> int:
        if self.fail:
            raise VectorIndexUnavailableError("simulated outage")
        return len(self.versions.get(knowledge_base, {})) + len(self.topics.get(knowledge_base, {}))

    async def drop(self, knowledge_base: UUID) -> None:
        self.versions.pop(knowledge_base, None)
        self.topics.pop(knowledge_base, None)


class InMemoryKnowledgeGraph:
    def __init__(self) -> None:
        self.graphs: dict[UUID, tuple[tuple[Topic, ...], dict[str, Provision]]] = {}
        self.fail = False

    def _graph(self, knowledge_base: UUID) -> tuple[tuple[Topic, ...], dict[str, Provision]]:
        if self.fail:
            raise GraphUnavailableError("simulated outage")
        return self.graphs.get(knowledge_base, ((), {}))

    async def provisions_in_force(
        self, topic: str, effective_date: date, *, knowledge_base: UUID
    ) -> list[ProvisionVersion]:
        _, provisions = self._graph(knowledge_base)
        found = [
            version
            for provision in provisions.values()
            if topic in provision.topics
            for version in [provision.version_on(effective_date)]
            if version is not None
        ]
        return sorted(found, key=lambda v: v.version_id)

    async def versions_in_force(
        self, provision_ids: Sequence[str], effective_date: date, *, knowledge_base: UUID
    ) -> list[ProvisionVersion]:
        _, provisions = self._graph(knowledge_base)
        found = [
            version
            for provision_id in provision_ids
            if provision_id in provisions
            for version in [provisions[provision_id].version_on(effective_date)]
            if version is not None
        ]
        return sorted(found, key=lambda v: v.version_id)

    async def cited_in_force(
        self, provision_ids: Sequence[str], effective_date: date, *, knowledge_base: UUID
    ) -> list[CitedVersion]:
        _, provisions = self._graph(knowledge_base)
        found = [
            CitedVersion(provision_id, version)
            for provision_id in provision_ids
            if provision_id in provisions
            for cited in provisions[provision_id].cites
            for version in [provisions[cited].version_on(effective_date)]
            if version is not None
        ]
        return sorted(found, key=lambda c: (c.cited_by, c.version.version_id))

    async def topics(self, *, knowledge_base: UUID) -> list[Topic]:
        topics, _ = self._graph(knowledge_base)
        return sorted(topics, key=lambda t: t.topic_id)

    async def write(
        self, knowledge_base: UUID, topics: Sequence[Topic], provisions: Sequence[Provision]
    ) -> None:
        if self.fail:
            raise GraphUnavailableError("simulated outage")
        self.graphs[knowledge_base] = (tuple(topics), {p.provision_id: p for p in provisions})

    async def count(self, knowledge_base: UUID) -> int:
        _, provisions = self._graph(knowledge_base)
        return sum(len(p.versions) for p in provisions.values())

    async def drop(self, knowledge_base: UUID) -> None:
        self.graphs.pop(knowledge_base, None)


class ScriptedEmbeddings:
    """Returns the vector scripted for each text; ``fail`` simulates an unavailable model."""

    def __init__(self, vectors: dict[str, Vector] | None = None, dimension: int = 8) -> None:
        self.vectors = dict(vectors or {})
        self.dimension = dimension
        self.fail = False
        self.calls: list[list[str]] = []

    async def embed(self, texts: list[str]) -> list[Vector]:
        self.calls.append(list(texts))
        if self.fail:
            raise EmbeddingUnavailableError("simulated outage")
        return [self.vectors.get(text, (1.0,) + (0.0,) * (self.dimension - 1)) for text in texts]
