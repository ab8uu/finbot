"""Publish the curated corpus: ``python -m finbot.jobs.publish_knowledge_base``.

Reads the corpus file, checks it, and makes it the active knowledge-base
version in PostgreSQL, Qdrant and Neo4j (UC-12 pre-condition 1). Docker
compose runs it once after migrations and model preparation; when the
active version was built from the same file and both stores still hold it,
it finishes without writing anything.

Embedding uses the local BGE-M3 from the cache prepared by
``prepare_models``; nothing is downloaded here.
"""

from __future__ import annotations

import asyncio

from finbot.config import Environment, KnowledgeBaseSettings
from finbot.infrastructure.clock import SystemClock
from finbot.infrastructure.database.session import build_engine, build_session_factory
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork
from finbot.infrastructure.embedding.local_embedding_service import (
    PROVISION_SEQUENCE_TOKENS,
    LocalEmbeddingService,
)
from finbot.infrastructure.graph.neo4j_knowledge_graph import Neo4jKnowledgeGraph
from finbot.infrastructure.logging import configure_logging, get_logger
from finbot.infrastructure.vector.qdrant_vector_index import QdrantVectorIndex
from finbot.orchestration.knowledge_base_publisher import KnowledgeBasePublisher, PublishResult
from finbot.services.retrieval.corpus import load_corpus

_logger = get_logger(__name__)


async def publish(settings: KnowledgeBaseSettings) -> PublishResult:
    """Wire the stores, publish, and close every connection."""
    corpus = load_corpus(settings.knowledge_base_corpus.read_bytes())
    engine = build_engine(settings.database_url.get_secret_value())
    vectors = QdrantVectorIndex(settings.qdrant_url)
    graph = Neo4jKnowledgeGraph(
        settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password.get_secret_value()
    )
    session_factory = build_session_factory(engine)
    embeddings = LocalEmbeddingService(max_sequence_tokens=PROVISION_SEQUENCE_TOKENS)
    try:
        publisher = KnowledgeBasePublisher(
            unit_of_work=lambda: SqlAlchemyUnitOfWork(session_factory),
            embeddings=embeddings,
            vectors=vectors,
            graph=graph,
            clock=SystemClock(),
            embedding_model=embeddings.model_id,
        )
        return await publisher.publish(corpus)
    finally:
        await graph.close()
        await vectors.close()
        await engine.dispose()


def main() -> None:
    """Publish the configured corpus and log what happened."""
    settings = KnowledgeBaseSettings()  # values come from the environment
    configure_logging(
        level=settings.log_level.value,
        renders_json=settings.environment is not Environment.DEVELOPMENT,
    )
    result = asyncio.run(publish(settings))
    _logger.info(
        "knowledge_base_ready",
        action=result.action.value,
        version=str(result.version.version_id),
        coverage_start=result.version.coverage_start.isoformat(),
        coverage_end=result.version.coverage_end.isoformat(),
    )


if __name__ == "__main__":
    main()
