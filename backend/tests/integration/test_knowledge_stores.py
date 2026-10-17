"""The Qdrant index and the Neo4j graph, written from the real corpus and read back.

Vectors here are synthetic (one direction per version), so these tests prove
the stores - date filtering, payload and graph round trips, citations
resolved to the version in force - without loading an embedding model.
"""

from __future__ import annotations

import math
from collections.abc import AsyncIterator
from datetime import date
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from finbot.domain.models.knowledge_base import ProvisionVersion
from finbot.infrastructure.graph.neo4j_knowledge_graph import Neo4jKnowledgeGraph
from finbot.infrastructure.vector.qdrant_vector_index import QdrantVectorIndex
from finbot.interfaces.embedding_service import Vector
from finbot.interfaces.knowledge_graph import GraphUnavailableError
from finbot.interfaces.vector_index import VectorIndexUnavailableError
from finbot.services.retrieval.corpus import Corpus, load_corpus
from tests.integration.conftest import NEO4J_TEST_PASSWORD

pytestmark = pytest.mark.integration

CORPUS = load_corpus(
    (Path(__file__).resolve().parents[2] / "corpus" / "income_tax_ordinance_2001.json").read_bytes()
)
LAST_DAY_TY2026 = date(2026, 6, 30)
LAST_DAY_TY2027 = date(2027, 6, 30)
TABLE_TY2026 = "ITO2001-SCH1-P1-DIV1-CL2-TY2026"
TABLE_TY2027 = "ITO2001-SCH1-P1-DIV1-CL2-TY2027"
DIMENSION = 32


def _axis(index: int, weight: float = 1.0) -> Vector:
    """A unit vector mostly along one axis; ``weight`` < 1 tilts it towards axis 0."""
    vector = [0.0] * DIMENSION
    vector[index] = weight
    vector[0] += math.sqrt(1 - weight**2)
    return tuple(vector)


def _versions(corpus: Corpus) -> dict[str, ProvisionVersion]:
    return {version.version_id: version for version in corpus.versions}


@pytest.fixture
async def index(qdrant_url: str) -> AsyncIterator[tuple[QdrantVectorIndex, UUID]]:
    store = QdrantVectorIndex(qdrant_url)
    knowledge_base = uuid4()
    await store.create(knowledge_base, DIMENSION)
    versions = CORPUS.versions
    await store.add_versions(
        knowledge_base, [(version, _axis(i + 1)) for i, version in enumerate(versions)]
    )
    await store.add_topics(
        knowledge_base,
        [(topic, _axis(len(versions) + i + 1)) for i, topic in enumerate(CORPUS.topics[:5])],
    )
    yield store, knowledge_base
    await store.drop(knowledge_base)
    await store.close()


@pytest.fixture
async def graph(neo4j_uri: str) -> AsyncIterator[tuple[Neo4jKnowledgeGraph, UUID]]:
    store = Neo4jKnowledgeGraph(neo4j_uri, "neo4j", NEO4J_TEST_PASSWORD)
    knowledge_base = uuid4()
    await store.write(knowledge_base, CORPUS.topics, CORPUS.provisions)
    yield store, knowledge_base
    await store.drop(knowledge_base)
    await store.close()


def _position(version_id: str) -> int:
    return [v.version_id for v in CORPUS.versions].index(version_id) + 1


async def test_the_index_holds_every_version_and_topic(
    index: tuple[QdrantVectorIndex, UUID],
) -> None:
    store, knowledge_base = index

    assert await store.count(knowledge_base) == len(CORPUS.versions) + 5
    assert await store.count(uuid4()) == 0


async def test_a_search_returns_only_versions_in_force_on_the_date(
    index: tuple[QdrantVectorIndex, UUID],
) -> None:
    store, knowledge_base = index
    query = _axis(_position(TABLE_TY2026), 0.9)

    on_2026 = await store.search(
        query, top_k=3, effective_date=LAST_DAY_TY2026, knowledge_base=knowledge_base
    )
    on_2027 = await store.search(
        query, top_k=50, effective_date=LAST_DAY_TY2027, knowledge_base=knowledge_base
    )
    undated = await store.search(
        query, top_k=50, effective_date=None, knowledge_base=knowledge_base
    )

    assert on_2026[0].version.version_id == TABLE_TY2026
    assert on_2026[0].score == pytest.approx(0.9, abs=1e-4)
    assert TABLE_TY2026 not in {chunk.version.version_id for chunk in on_2027}
    assert all(chunk.version.in_force_on(LAST_DAY_TY2027) for chunk in on_2027)
    assert len(undated) == len(CORPUS.versions)


async def test_the_payload_rebuilds_the_version_exactly(
    index: tuple[QdrantVectorIndex, UUID],
) -> None:
    store, knowledge_base = index
    expected = _versions(CORPUS)

    found = await store.search(
        _axis(_position(TABLE_TY2027)), top_k=50, effective_date=None, knowledge_base=knowledge_base
    )

    assert {chunk.version.version_id: chunk.version for chunk in found} == expected


async def test_similarities_score_only_the_named_versions(
    index: tuple[QdrantVectorIndex, UUID],
) -> None:
    store, knowledge_base = index
    query = _axis(_position("ITO2001-S12-SALARY"), 0.8)

    scores = await store.similarities(
        query,
        ["ITO2001-S12-SALARY", "ITO2001-S9-TAXABLE-INCOME", "NO-SUCH"],
        knowledge_base=knowledge_base,
    )

    assert set(scores) == {"ITO2001-S12-SALARY", "ITO2001-S9-TAXABLE-INCOME"}
    assert scores["ITO2001-S12-SALARY"] == pytest.approx(0.8, abs=1e-4)
    assert await store.similarities(query, [], knowledge_base=knowledge_base) == {}


async def test_topics_are_searched_apart_from_provisions(
    index: tuple[QdrantVectorIndex, UUID],
) -> None:
    store, knowledge_base = index
    first_topic_axis = len(CORPUS.versions) + 1

    matches = await store.search_topics(
        _axis(first_topic_axis), top_k=2, knowledge_base=knowledge_base
    )

    assert matches[0].topic_id == CORPUS.topics[0].topic_id
    assert matches[0].score == pytest.approx(1.0, abs=1e-4)


async def test_a_missing_index_reads_as_unavailable(qdrant_url: str) -> None:
    store = QdrantVectorIndex(qdrant_url)
    try:
        with pytest.raises(VectorIndexUnavailableError):
            await store.search(
                _axis(1), top_k=3, effective_date=LAST_DAY_TY2026, knowledge_base=uuid4()
            )
    finally:
        await store.close()


async def test_an_unreachable_index_is_unavailable() -> None:
    store = QdrantVectorIndex("http://127.0.0.1:1", timeout_seconds=2)
    try:
        with pytest.raises(VectorIndexUnavailableError):
            await store.search_topics(_axis(1), top_k=1, knowledge_base=uuid4())
        with pytest.raises(VectorIndexUnavailableError):
            await store.create(uuid4(), DIMENSION)
    finally:
        await store.close()


async def test_a_topic_resolves_to_the_version_in_force_on_each_date(
    graph: tuple[Neo4jKnowledgeGraph, UUID],
) -> None:
    store, knowledge_base = graph

    ty2026 = await store.provisions_in_force(
        "salaried_individual_rates", LAST_DAY_TY2026, knowledge_base=knowledge_base
    )
    ty2027 = await store.provisions_in_force(
        "salaried_individual_rates", LAST_DAY_TY2027, knowledge_base=knowledge_base
    )

    assert [v.version_id for v in ty2026] == [TABLE_TY2026]
    assert [v.version_id for v in ty2027] == [TABLE_TY2027]
    assert ty2027[0] == _versions(CORPUS)[TABLE_TY2027]


async def test_citations_follow_to_the_version_in_force(
    graph: tuple[Neo4jKnowledgeGraph, UUID],
) -> None:
    store, knowledge_base = graph

    cited_2026 = await store.cited_in_force(
        ["ITO2001-S149"], LAST_DAY_TY2026, knowledge_base=knowledge_base
    )
    cited_2027 = await store.cited_in_force(
        ["ITO2001-S149"], LAST_DAY_TY2027, knowledge_base=knowledge_base
    )

    assert {c.version.version_id for c in cited_2026} == {
        TABLE_TY2026,
        "ITO2001-S4AB-SURCHARGE-TY2026",
        "ITO2001-S61-1-CHARITABLE-DONATIONS",
        "ITO2001-S63-1-PENSION-FUND",
    }
    assert {c.version.version_id for c in cited_2027} == {
        TABLE_TY2027,
        "ITO2001-S4AB-SURCHARGE-TY2027",
        "ITO2001-S61-1-CHARITABLE-DONATIONS",
        "ITO2001-S63-1-PENSION-FUND",
    }
    assert {c.cited_by for c in cited_2027} == {"ITO2001-S149"}
    surcharge = next(c.version for c in cited_2027 if c.version.provision_id == "ITO2001-S4AB")
    assert surcharge == _versions(CORPUS)["ITO2001-S4AB-SURCHARGE-TY2027"]
    assert surcharge.amended_by is not None


async def test_named_provisions_resolve_to_their_version_in_force(
    graph: tuple[Neo4jKnowledgeGraph, UUID],
) -> None:
    store, knowledge_base = graph

    found = await store.versions_in_force(
        ["ITO2001-S12", "ITO2001-SCH1-P1-DIV1-CL2", "ITO2001-S999"],
        LAST_DAY_TY2027,
        knowledge_base=knowledge_base,
    )

    assert {v.version_id for v in found} == {"ITO2001-S12-SALARY", TABLE_TY2027}
    assert await store.versions_in_force([], LAST_DAY_TY2027, knowledge_base=knowledge_base) == []
    assert await store.cited_in_force([], LAST_DAY_TY2027, knowledge_base=knowledge_base) == []


async def test_a_date_outside_every_version_finds_nothing(
    graph: tuple[Neo4jKnowledgeGraph, UUID],
) -> None:
    store, knowledge_base = graph

    found = await store.provisions_in_force(
        "salary_income", date(2024, 6, 30), knowledge_base=knowledge_base
    )

    assert found == []


async def test_topics_keep_their_aliases_and_rewriting_replaces_the_graph(
    graph: tuple[Neo4jKnowledgeGraph, UUID],
) -> None:
    store, knowledge_base = graph

    assert await store.topics(knowledge_base=knowledge_base) == sorted(
        CORPUS.topics, key=lambda t: t.topic_id
    )
    assert await store.count(knowledge_base) == len(CORPUS.versions)

    await store.write(knowledge_base, CORPUS.topics, CORPUS.provisions)

    assert await store.count(knowledge_base) == len(CORPUS.versions)


async def test_an_unreachable_graph_is_unavailable() -> None:
    store = Neo4jKnowledgeGraph("bolt://127.0.0.1:1", "neo4j", "unused")
    try:
        with pytest.raises(GraphUnavailableError):
            await store.topics(knowledge_base=uuid4())
        with pytest.raises(GraphUnavailableError):
            await store.write(uuid4(), CORPUS.topics, CORPUS.provisions)
        with pytest.raises(GraphUnavailableError):
            await store.drop(uuid4())
    finally:
        await store.close()
