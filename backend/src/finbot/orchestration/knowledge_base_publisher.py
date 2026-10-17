"""Publish the curated corpus as the active knowledge-base version.

Publishing writes one new version to both stores before anything reads it:

1. a DRAFT row is committed, so a crash leaves a visible, inactive draft;
2. every provision version and topic is embedded and written to a fresh
   vector index, and the graph is written for the same version id;
3. both stores are counted - a version is activated only if each holds
   exactly what the corpus says;
4. in one transaction, the previously active version is retired and the new
   one activated, and the publication is audited.

Retrieval therefore always reads a complete version: the old one until the
switch, the new one after. A version is built from one corpus file with one
embedding model; a change to either is a new version, because vectors from
different models cannot be compared. Publishing the same file with the same
model again changes nothing - unless a store has lost the active version's data (a wiped volume),
in which case that same version is written again, so evidence ids stay valid.
Retired versions keep their stores; their evidence rows hold the text anyway.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID, uuid4

import structlog

from finbot.domain.enums import AuditAction, KnowledgeBaseStatus
from finbot.domain.models.audit import AuditEntry
from finbot.domain.models.knowledge_base import KnowledgeBaseVersion
from finbot.interfaces.clock import IClock
from finbot.interfaces.embedding_service import IEmbeddingService
from finbot.interfaces.knowledge_graph import IGraphWriter
from finbot.interfaces.repositories.unit_of_work import UnitOfWorkFactory
from finbot.interfaces.vector_index import IVectorIndexWriter
from finbot.services.retrieval.corpus import Corpus
from finbot.services.retrieval.embedding_texts import topic_text, version_text

_logger = structlog.get_logger(__name__)


class PublicationError(Exception):
    """A store did not end up holding the version; it was not activated."""


class PublishAction(StrEnum):
    """What publishing did."""

    PUBLISHED = "published"
    UNCHANGED = "unchanged"
    REPAIRED = "repaired"


@dataclass(frozen=True, slots=True)
class PublishResult:
    """The active version after publishing, and how it got there."""

    version: KnowledgeBaseVersion
    action: PublishAction


class KnowledgeBasePublisher:
    """Writes a corpus to the vector index and the graph, then activates it."""

    def __init__(
        self,
        unit_of_work: UnitOfWorkFactory,
        embeddings: IEmbeddingService,
        vectors: IVectorIndexWriter,
        graph: IGraphWriter,
        clock: IClock,
        *,
        embedding_model: str,
    ) -> None:
        """Stores, the embedding model (and the id recorded for it) and time."""
        self._unit_of_work = unit_of_work
        self._embeddings = embeddings
        self._embedding_model = embedding_model
        self._vectors = vectors
        self._graph = graph
        self._clock = clock

    async def publish(self, corpus: Corpus) -> PublishResult:
        """Make ``corpus`` the active knowledge base, doing only the work needed."""
        async with self._unit_of_work() as unit:
            active = await unit.knowledge_base.active_version()
            latest = await unit.knowledge_base.latest_built_from(
                corpus.digest, self._embedding_model
            )
        if active is not None and (active.corpus_digest, active.embedding_model) == (
            corpus.digest,
            self._embedding_model,
        ):
            if await self._holds(active.version_id, corpus):
                _logger.info("knowledge_base_unchanged", version=str(active.version_id))
                return PublishResult(active, PublishAction.UNCHANGED)
            await self._write(active.version_id, corpus)
            await self._verify(active.version_id, corpus)
            _logger.warning("knowledge_base_repaired", version=str(active.version_id))
            return PublishResult(active, PublishAction.REPAIRED)

        draft = (
            latest if latest is not None and latest.status is KnowledgeBaseStatus.DRAFT else None
        )
        if draft is None:
            draft = KnowledgeBaseVersion(
                version_id=uuid4(),
                label=corpus.label,
                status=KnowledgeBaseStatus.DRAFT,
                coverage_start=corpus.coverage_start,
                coverage_end=corpus.coverage_end,
                corpus_digest=corpus.digest,
                embedding_model=self._embedding_model,
                provision_count=len(corpus.versions),
                created_at=self._clock.now(),
            )
            async with self._unit_of_work() as unit:
                await unit.knowledge_base.add_version(draft)
                await unit.commit()
        await self._write(draft.version_id, corpus)
        await self._verify(draft.version_id, corpus)
        return PublishResult(await self._activate(draft, corpus), PublishAction.PUBLISHED)

    async def _write(self, knowledge_base: UUID, corpus: Corpus) -> None:
        versions, topics = corpus.versions, corpus.topics
        vectors = await self._embeddings.embed(
            [version_text(v) for v in versions] + [topic_text(t) for t in topics]
        )
        await self._vectors.create(knowledge_base, len(vectors[0]))
        await self._vectors.add_versions(
            knowledge_base, list(zip(versions, vectors[: len(versions)], strict=True))
        )
        await self._vectors.add_topics(
            knowledge_base, list(zip(topics, vectors[len(versions) :], strict=True))
        )
        await self._graph.write(knowledge_base, topics, corpus.provisions)

    async def _holds(self, knowledge_base: UUID, corpus: Corpus) -> bool:
        indexed = await self._vectors.count(knowledge_base)
        linked = await self._graph.count(knowledge_base)
        return indexed == len(corpus.versions) + len(corpus.topics) and linked == len(
            corpus.versions
        )

    async def _verify(self, knowledge_base: UUID, corpus: Corpus) -> None:
        if not await self._holds(knowledge_base, corpus):
            raise PublicationError(f"stores do not hold knowledge base {knowledge_base}")

    async def _activate(self, draft: KnowledgeBaseVersion, corpus: Corpus) -> KnowledgeBaseVersion:
        now = self._clock.now()
        active = draft.activated(now)
        async with self._unit_of_work() as unit:
            previous = await unit.knowledge_base.active_version()
            if previous is not None:
                await unit.knowledge_base.save_version(previous.retired())
            await unit.knowledge_base.save_version(active)
            await unit.audit.record(
                AuditEntry(
                    AuditAction.KNOWLEDGE_BASE_PUBLISHED,
                    now,
                    None,
                    {
                        "knowledge_base_version": str(active.version_id),
                        "corpus_id": corpus.corpus_id,
                        "corpus_digest": corpus.digest,
                        "embedding_model": self._embedding_model,
                        "provision_versions": len(corpus.versions),
                        "coverage_start": corpus.coverage_start.isoformat(),
                        "coverage_end": corpus.coverage_end.isoformat(),
                        "retired_version": None if previous is None else str(previous.version_id),
                    },
                )
            )
            await unit.commit()
        _logger.info("knowledge_base_published", version=str(active.version_id))
        return active
