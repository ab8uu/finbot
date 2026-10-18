"""UC-12 end to end on real PostgreSQL, Qdrant and Neo4j.

The first tests use scripted embeddings (one direction per provision), so
they prove the wiring - publication, activation, dated retrieval through
both stores, evidence rows and audit entries - in seconds. The last test
runs the publishing job itself with the real BGE-M3 and asks the demo
question in all three languages.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from finbot.config import KnowledgeBaseSettings
from finbot.domain.enums import RetrievalMode, RetrievalPurpose, UserRole
from finbot.domain.models.user import User
from finbot.infrastructure.clock import SystemClock
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork
from finbot.infrastructure.embedding.local_embedding_service import (
    PROVISION_SEQUENCE_TOKENS,
    LocalEmbeddingService,
)
from finbot.infrastructure.graph.neo4j_knowledge_graph import Neo4jKnowledgeGraph
from finbot.infrastructure.vector.qdrant_vector_index import QdrantVectorIndex
from finbot.jobs.publish_knowledge_base import publish
from finbot.orchestration.evidence_retrieval import EvidenceRetrieval, RetrievalRequest
from finbot.orchestration.knowledge_base_publisher import KnowledgeBasePublisher, PublishAction
from finbot.services.retrieval.embedding_texts import topic_text, version_text
from finbot.services.retrieval.retriever import EvidenceRetriever
from tests.fakes.knowledge_stores import ScriptedEmbeddings
from tests.integration.conftest import NEO4J_TEST_PASSWORD
from tests.unit.services.retrieval.knowledge_base import CORPUS, CORPUS_FILE, axis, query

pytestmark = pytest.mark.integration

SessionFactory = async_sessionmaker[AsyncSession]
DEMO = Path(__file__).resolve().parents[2] / "fixtures" / "demo"
S12 = "ITO2001-S12-SALARY"
S149 = "ITO2001-S149-1-SALARY-WITHHOLDING"
SCRIPTED = "scripted-axes@1"


@pytest.fixture
async def stores(
    qdrant_url: str, neo4j_uri: str
) -> AsyncIterator[tuple[QdrantVectorIndex, Neo4jKnowledgeGraph]]:
    vectors = QdrantVectorIndex(qdrant_url)
    graph = Neo4jKnowledgeGraph(neo4j_uri, "neo4j", NEO4J_TEST_PASSWORD)
    yield vectors, graph
    await graph.close()
    await vectors.close()


async def _user(session_factory: SessionFactory) -> UUID:
    user = User(
        user_id=uuid4(),
        full_name="Retrieval Test",
        email=f"retrieval.{uuid4().hex}@example.test",
        password_hash="$2b$04$hash",
        role=UserRole.CITIZEN,
        created_at=datetime(2026, 10, 17, tzinfo=UTC),
    )
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.users.add(user)
        await unit.commit()
    return user.user_id


def _scripted() -> ScriptedEmbeddings:
    embeddings = ScriptedEmbeddings(dimension=len(axis("background")))
    for version in CORPUS.versions:
        embeddings.vectors[version_text(version)] = axis(version.version_id)
    for topic in CORPUS.topics:
        embeddings.vectors[topic_text(topic)] = axis(topic.topic_id)
    return embeddings


async def test_a_published_corpus_is_retrieved_version_correct_and_recorded(
    session_factory: SessionFactory, stores: tuple[QdrantVectorIndex, Neo4jKnowledgeGraph]
) -> None:
    vectors, graph = stores
    embeddings = _scripted()
    publisher = KnowledgeBasePublisher(
        lambda: SqlAlchemyUnitOfWork(session_factory),
        embeddings,
        vectors,
        graph,
        SystemClock(),
        embedding_model=SCRIPTED,
    )
    published = await publisher.publish(CORPUS)
    assert published.action in {PublishAction.PUBLISHED, PublishAction.UNCHANGED}
    knowledge_base = published.version.version_id
    question = "how is my salary taxed and who deducts it"
    embeddings.vectors[question] = query(
        {
            S149: 0.6,
            "salary_withholding": 0.5,
            S12: 0.45,
            "salary_income": 0.3,
            "ITO2001-SCH1-P1-DIV1-CL2-TY2027": 0.3,
        }
    )
    user_id = await _user(session_factory)
    retrieval = EvidenceRetrieval(
        lambda: SqlAlchemyUnitOfWork(session_factory),
        EvidenceRetriever(embeddings, vectors, graph),
        SystemClock(),
        embedding_model=SCRIPTED,
    )

    outcome = await retrieval.retrieve(
        # Every admitted provision, so the cited table is there however ties fall.
        RetrievalRequest(
            user_id, question, RetrievalPurpose.QUESTION, selected_tax_year=2027, top_k=10
        )
    )

    assert outcome.knowledge_base.version_id == knowledge_base
    assert outcome.mode is RetrievalMode.FULL
    returned = [e.provision.version_id for e in outcome.evidence]
    assert set(returned[:2]) == {S149, S12}
    assert "ITO2001-SCH1-P1-DIV1-CL2-TY2027" in returned
    assert "ITO2001-SCH1-P1-DIV1-CL2-TY2026" not in returned
    assert all(e.provision.in_force_on(date(2027, 6, 30)) for e in outcome.evidence)
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        stored = await unit.knowledge_base.get_evidence([e.evidence_id for e in outcome.evidence])
        actions = (
            await unit._require_session().execute(
                text("SELECT action, details FROM audit_log_entries WHERE actor_id = :id"),
                {"id": user_id},
            )
        ).all()
    assert [record.provision_version_id for record in stored] == [
        e.provision.version_id for e in outcome.evidence
    ]
    table = next(r for r in stored if r.provision_version_id.endswith("CL2-TY2027"))
    assert table.effective_date == date(2026, 7, 1)
    assert table.snippet.startswith("(2) Where the income of an individual")
    ((action, details),) = actions
    assert action == "evidence.retrieved"
    assert details["effective_date"] == "2027-06-30"
    assert details["knowledge_base_version"] == str(knowledge_base)


@pytest.mark.models
async def test_the_publishing_job_indexes_the_corpus_for_the_demo_question(
    session_factory: SessionFactory,
    migrated_database_url: str,
    qdrant_url: str,
    neo4j_uri: str,
    stores: tuple[QdrantVectorIndex, Neo4jKnowledgeGraph],
) -> None:
    import json  # noqa: PLC0415 - only this test reads the demo questions

    settings = KnowledgeBaseSettings(
        database_url=SecretStr(migrated_database_url),
        qdrant_url=qdrant_url,
        neo4j_uri=neo4j_uri,
        neo4j_password=SecretStr(NEO4J_TEST_PASSWORD),
        knowledge_base_corpus=CORPUS_FILE,
    )
    result = await publish(settings)
    assert result.action is PublishAction.PUBLISHED
    again = await publish(settings)
    assert again.action is PublishAction.UNCHANGED
    assert again.version.version_id == result.version.version_id

    vectors, graph = stores
    demo = json.loads((DEMO / "questions.json").read_text(encoding="utf-8"))["supported"]
    model = LocalEmbeddingService(max_sequence_tokens=PROVISION_SEQUENCE_TOKENS)
    retrieval = EvidenceRetrieval(
        lambda: SqlAlchemyUnitOfWork(session_factory),
        EvidenceRetriever(model, vectors, graph),
        SystemClock(),
        embedding_model=model.model_id,
    )
    user_id = await _user(session_factory)
    for language, question in demo["variants"].items():
        outcome = await retrieval.retrieve(
            RetrievalRequest(
                user_id, question, RetrievalPurpose.QUESTION, selected_tax_year=demo["tax_year"]
            )
        )
        found = {e.provision.version_id for e in outcome.evidence}
        assert set(demo["expected_provisions"]) <= found, (language, found)
