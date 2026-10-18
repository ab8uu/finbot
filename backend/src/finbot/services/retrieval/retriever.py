"""UC-12 steps 2-6: find the provisions relevant to a masked question, as in force on one date.

Retrieval works at the two levels LightRAG describes, over FinBot's own
dated provision graph:

* low level - the question is embedded and every provision version in force
  on the effective date is ranked by its similarity to it (step 3);
* high level - topics are ranked for the question: first those it names in
  its own words (each topic carries English, Urdu and Roman Urdu aliases),
  then the rest by similarity; each provision takes the rank of its best
  topic, read from the graph as in force on the date;

then it follows the graph (step 4): the three best provisions so far lead,
one hop along their citations, to the provisions they cite, each resolved to
the version in force on the date. The routes are fused by rank (see
``evidence_assembler``) and the best ``top_k`` returned.

A provision is returned only if something says it is relevant: similarity at
or above ``ITEM_FLOOR``, a topic the question is about, or a citation from a
top provision. A question is out of scope (E1.3, an empty set) when no
provision reaches ``SCOPE_FLOOR`` and it names no topic.

When a store is down the result is still version-correct, but labelled:

* vector index or embedding model down (E2.3): only topics the question
  names are used, and the graph is traversed from them;
* graph down (E3.4): similarity alone, dated by the dates stored on each
  indexed version, with no topics and no citations followed.

If both are down there is nothing to retrieve from, and that is an error.
"""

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
# How many in-force versions get a similarity rank; more than the curated corpus holds.
VECTOR_CANDIDATES = 50
TOPIC_CANDIDATES = 50
# Cosine similarities for FinBot's fine-tuned BGE-M3. They belong to that model: another
# model scores on another scale, so they must be set again for it (docs/decisions.md).
# A provision this close is relevant on its own wording, and one of the three closest
# topics this close is a topic the question is about. Both were set from the BGE-M3
# training data's validation questions, not from the retrieval evaluation set.
ITEM_FLOOR = 0.45
TOPIC_FLOOR = 0.45
CLOSEST_TOPICS = 3
# A question with no provision this close, naming no topic, is out of scope. Kept from
# the pretrained model: out-of-scope questions still score at most 0.44 on both models.
SCOPE_FLOOR = 0.45
# How many of the best provisions have their citations followed.
CITATION_SEEDS = 3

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
    # Topics the caller already detected (the Router Agent's intent, UC-10 step 2).
    topics: tuple[str, ...] = ()
    # False when the index was embedded by a different model than the one embedding
    # the question: their vectors cannot be compared, so the index is as good as down.
    vectors_comparable: bool = True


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
        """High-level topics, then one hop along the citations of the best provisions."""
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
        """Similarity ranks for versions beyond the searched candidates, if there are any."""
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
        """E2.3: only the topics the question names, traversed in the graph."""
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
