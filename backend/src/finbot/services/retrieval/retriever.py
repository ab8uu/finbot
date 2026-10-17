"""UC-12 steps 2-6: find the provisions relevant to a masked question, as in force on one date.

Retrieval works at the two levels LightRAG describes, over FinBot's own
dated provision graph:

* low level - the question is embedded and the vector index returns the
  provision versions closest to it, filtered to those in force on the
  effective date (step 3);
* high level - the question is matched to topics, and the graph returns the
  provisions indexed under each matching topic, again as in force on the date;

and then follows the graph (step 4): every provision found so far that is
relevant leads, one hop along its citations, to the provisions it cites, each
resolved to the version in force on the date. A provision found through a
topic or a citation scores half for what led to it and half for its own
similarity to the question, so a cited provision that has nothing to do with
the question does not crowd out one that does.

When a store is down the result is still version-correct, but labelled:

* vector index or embedding model down (E2.3): the question's words are
  matched to topic aliases, and the graph is traversed from those topics;
  there is no similarity, so scores only order the set;
* graph down (E3.4): vector results alone, dated by the dates stored on each
  indexed version, with no topics and no citations followed.

If both are down there is nothing to retrieve from, and that is an error.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from uuid import UUID

import structlog

from finbot.domain.enums import EvidenceRoute, RetrievalMode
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
# How many versions and topics the vector index is asked for before ranking.
VECTOR_CANDIDATES = 12
TOPIC_CANDIDATES = 3
# Cosine similarity below which a provision or topic is not relevant to the question.
# Calibrated on the retrieval evaluation set (docs/evaluation/m4-retrieval.json).
RELEVANCE_FLOOR = 0.5
# A provision reached through a topic or a citation: this share of its score comes
# from what led to it, the rest from its own similarity to the question.
LINK_WEIGHT = 0.5
# Degraded topic lookup (E2.3) has no similarity: the first topic matched scores 1,
# later ones less, and what they cite less again.
DEGRADED_CITATION_FACTOR = 0.5

_logger = structlog.get_logger(__name__)


class RetrievalUnavailableError(Exception):
    """Neither the vector index nor the graph can be read: there is nothing to search."""


@dataclass(frozen=True, slots=True)
class EvidenceQuery:
    """What one retrieval needs. The question must already be masked (UC-12 pre-condition 2)."""

    masked_query: str
    effective_date: date
    knowledge_base: UUID
    top_k: int = DEFAULT_TOP_K
    topics: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class EvidenceSet:
    """The ranked evidence and how it was found."""

    evidence: tuple[RetrievedEvidence, ...]
    mode: RetrievalMode


class EvidenceRetriever:
    """Stateless across calls; one instance serves every retrieval."""

    def __init__(
        self, embeddings: IEmbeddingService, vectors: IVectorQuery, graph: IGraphQuery
    ) -> None:
        """The embedding model, the vector index and the graph."""
        self._embeddings = embeddings
        self._vectors = vectors
        self._graph = graph

    async def retrieve(self, query: EvidenceQuery) -> EvidenceSet:
        """Steps 2-6, falling back as E2.3 and E3.4 describe."""
        if query.top_k < 1:
            raise ValueError("top_k must be at least 1")
        try:
            return await self._full(query)
        except (EmbeddingUnavailableError, VectorIndexUnavailableError) as error:
            _logger.warning("retrieval_degraded_no_vector", reason=type(error).__name__)
            return await self._topic_lookup(query)

    async def _full(self, query: EvidenceQuery) -> EvidenceSet:
        vector = (await self._embeddings.embed([query.masked_query]))[0]
        chunks = await self._vectors.search(
            vector,
            top_k=VECTOR_CANDIDATES,
            effective_date=query.effective_date,
            knowledge_base=query.knowledge_base,
        )
        topics = await self._vectors.search_topics(
            vector, top_k=TOPIC_CANDIDATES, knowledge_base=query.knowledge_base
        )
        relevant = [chunk for chunk in chunks if chunk.score >= RELEVANCE_FLOOR]
        pool = _vector_pool(query.effective_date, relevant)
        mode = RetrievalMode.FULL
        try:
            await self._expand(pool, query, vector, topics)
        except GraphUnavailableError as error:
            _logger.warning("retrieval_degraded_no_graph", reason=type(error).__name__)
            pool = _vector_pool(query.effective_date, relevant)
            mode = RetrievalMode.DEGRADED_NO_GRAPH
        evidence = pool.assemble(
            knowledge_base=query.knowledge_base, top_k=query.top_k, floor=RELEVANCE_FLOOR
        )
        return EvidenceSet(evidence, mode)

    async def _expand(
        self, pool: EvidencePool, query: EvidenceQuery, vector: Vector, topics: list[TopicMatch]
    ) -> None:
        """High-level topics, then one hop along citations from everything relevant."""
        day, kb = query.effective_date, query.knowledge_base
        via_topic: list[tuple[ProvisionVersion, float]] = []
        relevant_topics = [match for match in topics if match.score >= RELEVANCE_FLOOR]
        for match in relevant_topics:
            for version in await self._graph.provisions_in_force(
                match.topic_id, day, knowledge_base=kb
            ):
                via_topic.append((version, match.score))
        own = await self._own_scores(vector, [version for version, _ in via_topic], kb)
        for version, topic_score in via_topic:
            pool.add(version, _linked(topic_score, own[version.version_id]), EvidenceRoute.TOPIC)

        seeds = pool.seeds(RELEVANCE_FLOOR)
        cited = await self._graph.cited_in_force(sorted(seeds), day, knowledge_base=kb)
        own = await self._own_scores(vector, [c.version for c in cited], kb)
        for citation in cited:
            score = _linked(seeds[citation.cited_by], own[citation.version.version_id])
            pool.add(
                citation.version, score, EvidenceRoute.CROSS_REFERENCE, cited_by=citation.cited_by
            )

    async def _own_scores(
        self, vector: Vector, versions: Sequence[ProvisionVersion], knowledge_base: UUID
    ) -> dict[str, float]:
        ids = sorted({version.version_id for version in versions})
        scores = await self._vectors.similarities(vector, ids, knowledge_base=knowledge_base)
        return {version_id: scores.get(version_id, 0.0) for version_id in ids}

    async def _topic_lookup(self, query: EvidenceQuery) -> EvidenceSet:
        """E2.3: topics by alias, traversed in the graph; no similarity, so no floor."""
        day, kb = query.effective_date, query.knowledge_base
        try:
            known = await self._graph.topics(knowledge_base=kb)
            detected = detect_topics(query.masked_query, known)
            topic_ids = list(dict.fromkeys([*query.topics, *detected]))[:TOPIC_CANDIDATES]
            pool = EvidencePool(day)
            for rank, topic_id in enumerate(topic_ids):
                for version in await self._graph.provisions_in_force(
                    topic_id, day, knowledge_base=kb
                ):
                    pool.add(version, 1 / (1 + rank), EvidenceRoute.TOPIC)
            seeds = pool.seeds(0.0)
            for citation in await self._graph.cited_in_force(sorted(seeds), day, knowledge_base=kb):
                pool.add(
                    citation.version,
                    seeds[citation.cited_by] * DEGRADED_CITATION_FACTOR,
                    EvidenceRoute.CROSS_REFERENCE,
                    cited_by=citation.cited_by,
                )
        except GraphUnavailableError as error:
            raise RetrievalUnavailableError("vector index and graph both unavailable") from error
        evidence = pool.assemble(knowledge_base=kb, top_k=query.top_k, floor=0.0)
        return EvidenceSet(evidence, RetrievalMode.DEGRADED_NO_VECTOR)


def _vector_pool(effective_date: date, chunks: Sequence[EvidenceChunk]) -> EvidencePool:
    pool = EvidencePool(effective_date)
    for chunk in chunks:
        pool.add(chunk.version, chunk.score, EvidenceRoute.VECTOR)
    return pool


def _linked(anchor: float, own: float) -> float:
    return LINK_WEIGHT * anchor + (1 - LINK_WEIGHT) * own
