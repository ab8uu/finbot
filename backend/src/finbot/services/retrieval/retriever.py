from __future__ import annotations

from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from uuid import UUID

import structlog

from finbot.domain.enums import RetrievalMode
from finbot.domain.models.knowledge_base import ProvisionVersion, RetrievedEvidence
from finbot.interfaces.embedding_service import (
    EmbeddingUnavailableError,
    IEmbeddingService,
    Vector,
)
from finbot.interfaces.knowledge_graph import GraphUnavailableError, IGraphQuery
from finbot.interfaces.vector_index import (
    EvidenceChunk,
    IVectorQuery,
    TopicMatch,
    VectorIndexUnavailableError,
)
from finbot.services.retrieval.evidence_assembler import EvidencePool
from finbot.services.retrieval.topic_lookup import detect_topics

DEFAULT_TOP_K = 5
VECTOR_CANDIDATES = 50
TOPIC_CANDIDATES = 50
ITEM_FLOOR = 0.45
TOPIC_FLOOR = 0.45
CLOSEST_TOPICS = 3
SCOPE_FLOOR = 0.45
CITATION_SEEDS = 3

_logger = structlog.get_logger(__name__)


class RetrievalUnavailableError(Exception): ...


@dataclass(frozen=True, slots=True)
class EvidenceQuery:
    masked_query: str
    effective_date: date
    knowledge_base: UUID
    top_k: int = DEFAULT_TOP_K
    topics: tuple[str, ...] = ()
    vectors_comparable: bool = True


@dataclass(frozen=True, slots=True)
class EvidenceSet:
    evidence: tuple[RetrievedEvidence, ...]
    mode: RetrievalMode


class EvidenceRetriever:
    def __init__(
        self, embeddings: IEmbeddingService, vectors: IVectorQuery, graph: IGraphQuery
    ) -> None:
        self._embeddings = embeddings
        self._vectors = vectors
        self._graph = graph

    async def retrieve(self, query: EvidenceQuery) -> EvidenceSet:
        if query.top_k < 1:
            raise ValueError("top_k must be at least 1")
        if not query.vectors_comparable:
            _logger.error("retrieval_index_embedded_by_another_model")
            return await self._topic_lookup(query)
        try:
            return await self._full(query)
        except (EmbeddingUnavailableError, VectorIndexUnavailableError) as error:
            _logger.warning("retrieval_degraded_no_vector", reason=type(error).__name__)
            return await self._topic_lookup(query)

    async def _full(self, query: EvidenceQuery) -> EvidenceSet:
        day, kb = query.effective_date, query.knowledge_base
        vector = (await self._embeddings.embed([query.masked_query]))[0]
        chunks = await self._vectors.search(
            vector, top_k=VECTOR_CANDIDATES, effective_date=day, knowledge_base=kb
        )
        topic_matches = await self._vectors.search_topics(
            vector, top_k=TOPIC_CANDIDATES, knowledge_base=kb
        )
        in_scope = bool(chunks) and chunks[0].score >= SCOPE_FLOOR
        try:
            named = await self._named_topics(query)
            if not (in_scope or named):
                return EvidenceSet((), RetrievalMode.FULL)
            pool = _similarity_pool(day, chunks)
            await self._expand(
                pool, query, vector=vector, chunks=chunks, topic_matches=topic_matches, named=named
            )
            mode = RetrievalMode.FULL
        except GraphUnavailableError as error:
            _logger.warning("retrieval_degraded_no_graph", reason=type(error).__name__)
            if not in_scope:
                return EvidenceSet((), RetrievalMode.DEGRADED_NO_GRAPH)
            pool = _similarity_pool(day, chunks)
            mode = RetrievalMode.DEGRADED_NO_GRAPH
        return EvidenceSet(pool.assemble(knowledge_base=kb, top_k=query.top_k), mode)

    async def _named_topics(self, query: EvidenceQuery) -> list[str]:
        known = await self._graph.topics(knowledge_base=query.knowledge_base)
        detected = detect_topics(query.masked_query, known)
        known_ids = {topic.topic_id for topic in known}
        return [t for t in dict.fromkeys([*query.topics, *detected]) if t in known_ids]

    async def _expand(
        self,
        pool: EvidencePool,
        query: EvidenceQuery,
        *,
        vector: Vector,
        chunks: Sequence[EvidenceChunk],
        topic_matches: Sequence[TopicMatch],
        named: Sequence[str],
    ) -> None:
        day, kb = query.effective_date, query.knowledge_base
        ordered = [*named, *(m.topic_id for m in topic_matches if m.topic_id not in named)]
        closest = {m.topic_id for m in topic_matches[:CLOSEST_TOPICS] if m.score >= TOPIC_FLOOR}
        relevant = set(named) | closest
        for rank, topic_id in enumerate(ordered, start=1):
            for version in await self._graph.provisions_in_force(topic_id, day, knowledge_base=kb):
                pool.rank_by_topic(version, rank, relevant=topic_id in relevant)
        seeds = pool.seeds(CITATION_SEEDS)
        cited = await self._graph.cited_in_force(seeds, day, knowledge_base=kb)
        for citation in cited:
            pool.cite(
                citation.version, seeds.index(citation.cited_by) + 1, cited_by=citation.cited_by
            )
        unranked = [c.version for c in cited if not pool.has_similarity(c.version.version_id)]
        await self._rank_by_similarity(pool, vector, chunks, unranked, kb)

    async def _rank_by_similarity(
        self,
        pool: EvidencePool,
        vector: Vector,
        chunks: Sequence[EvidenceChunk],
        versions: Sequence[ProvisionVersion],
        knowledge_base: UUID,
    ) -> None:
        if not versions:
            return
        ids = sorted({version.version_id for version in versions})
        scores = await self._vectors.similarities(vector, ids, knowledge_base=knowledge_base)
        ascending = sorted(-chunk.score for chunk in chunks)
        for version in versions:
            score = scores.get(version.version_id)
            if score is not None:
                rank = bisect_left(ascending, -score) + 1
                pool.rank_by_similarity(version, rank, relevant=score >= ITEM_FLOOR)

    async def _topic_lookup(self, query: EvidenceQuery) -> EvidenceSet:
        day, kb = query.effective_date, query.knowledge_base
        try:
            named = await self._named_topics(query)
            pool = EvidencePool(day)
            for rank, topic_id in enumerate(named, start=1):
                for version in await self._graph.provisions_in_force(
                    topic_id, day, knowledge_base=kb
                ):
                    pool.rank_by_topic(version, rank, relevant=True)
            seeds = pool.seeds(CITATION_SEEDS)
            for citation in await self._graph.cited_in_force(seeds, day, knowledge_base=kb):
                pool.cite(
                    citation.version, seeds.index(citation.cited_by) + 1, cited_by=citation.cited_by
                )
        except GraphUnavailableError as error:
            raise RetrievalUnavailableError("vector index and graph both unavailable") from error
        evidence = pool.assemble(knowledge_base=kb, top_k=query.top_k)
        return EvidenceSet(evidence, RetrievalMode.DEGRADED_NO_VECTOR)


def _similarity_pool(effective_date: date, chunks: Sequence[EvidenceChunk]) -> EvidencePool:
    pool = EvidencePool(effective_date)
    for rank, chunk in enumerate(chunks, start=1):
        pool.rank_by_similarity(chunk.version, rank, relevant=chunk.score >= ITEM_FLOOR)
    return pool
