"""Measure UC-12 retrieval on the evaluation questions, against the real stores and model.

The curated corpus is embedded with the local BGE-M3 and written to real
Qdrant and Neo4j containers (testcontainers, the same images as the
integration suite). Each question in ``tests/fixtures/retrieval/questions.json``
is then asked, in English, Urdu and Roman Urdu, of five retrieval set-ups:

* plain RAG - the closest five provisions, ignoring dates: the usual baseline;
* dated vector - similarity alone, limited to the law in force on the date
  (what UC-12 E3.4 falls back to when the graph is down);
* graph, no aliases - the full retriever, but blind to the words a question
  uses for a topic, so topics count only by similarity;
* graph-enhanced - the full retriever (what UC-12 runs normally);
* topic lookup - aliases and graph only (what E2.3 falls back to).

For each it reports, per language: recall (share of the expected provisions
returned), all-found (every expected provision returned), MRR (1 / rank of
the first expected provision), precision, version correctness (share of
returned provisions in force on the effective date), out-of-scope rejection
(an empty set for the questions FinBot cannot answer) and cross-language
equivalence (the three languages return the same set).

Writes ``docs/evaluation/m4-retrieval.json`` and prints a Markdown table.
Needs Docker and the cached BGE-M3 (``python -m finbot.jobs.prepare_models``).

Usage (from backend/): uv run python -m scripts.evaluate_retrieval
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from testcontainers.neo4j import Neo4jContainer
from testcontainers.qdrant import QdrantContainer
from tests.integration.conftest import NEO4J_IMAGE, NEO4J_TEST_PASSWORD, QDRANT_IMAGE

from finbot.domain.models.knowledge_base import Provision, ProvisionVersion, Topic
from finbot.domain.tax_year import tax_year_end
from finbot.infrastructure.embedding.local_embedding_service import (
    PROVISION_SEQUENCE_TOKENS,
    LocalEmbeddingService,
)
from finbot.infrastructure.graph.neo4j_knowledge_graph import Neo4jKnowledgeGraph
from finbot.infrastructure.vector.qdrant_vector_index import QdrantVectorIndex
from finbot.interfaces.embedding_service import EmbeddingUnavailableError, Vector
from finbot.interfaces.knowledge_graph import CitedVersion, GraphUnavailableError, IGraphQuery
from finbot.services.retrieval.corpus import Corpus, load_corpus
from finbot.services.retrieval.embedding_texts import topic_text, version_text
from finbot.services.retrieval.retriever import DEFAULT_TOP_K, EvidenceQuery, EvidenceRetriever

BACKEND = Path(__file__).resolve().parents[1]
CORPUS_FILE = BACKEND / "corpus" / "income_tax_ordinance_2001.json"
QUESTIONS = BACKEND / "tests" / "fixtures" / "retrieval" / "questions.json"
DEMO_QUESTIONS = BACKEND / "tests" / "fixtures" / "demo" / "questions.json"
OUTPUT = BACKEND.parent / "docs" / "evaluation" / "m4-retrieval.json"
LANGUAGES = ("EN", "UR", "ROMAN_UR")
Retrieve = Callable[[str, date], Awaitable[list[ProvisionVersion]]]


class _DownGraph:
    """A graph that is unavailable, for the dated-vector set-up."""

    async def provisions_in_force(
        self, topic: str, effective_date: date, *, knowledge_base: UUID
    ) -> list[ProvisionVersion]:
        raise GraphUnavailableError("disabled for the evaluation")

    async def versions_in_force(
        self, provision_ids: Sequence[str], effective_date: date, *, knowledge_base: UUID
    ) -> list[ProvisionVersion]:
        raise GraphUnavailableError("disabled for the evaluation")

    async def cited_in_force(
        self, provision_ids: Sequence[str], effective_date: date, *, knowledge_base: UUID
    ) -> list[CitedVersion]:
        raise GraphUnavailableError("disabled for the evaluation")

    async def topics(self, *, knowledge_base: UUID) -> list[Topic]:
        raise GraphUnavailableError("disabled for the evaluation")


class _NoAliasGraph:
    """The real graph, with every topic's aliases hidden."""

    def __init__(self, graph: IGraphQuery) -> None:
        self._graph = graph

    async def provisions_in_force(
        self, topic: str, effective_date: date, *, knowledge_base: UUID
    ) -> list[ProvisionVersion]:
        return await self._graph.provisions_in_force(
            topic, effective_date, knowledge_base=knowledge_base
        )

    async def versions_in_force(
        self, provision_ids: Sequence[str], effective_date: date, *, knowledge_base: UUID
    ) -> list[ProvisionVersion]:
        return await self._graph.versions_in_force(
            provision_ids, effective_date, knowledge_base=knowledge_base
        )

    async def cited_in_force(
        self, provision_ids: Sequence[str], effective_date: date, *, knowledge_base: UUID
    ) -> list[CitedVersion]:
        return await self._graph.cited_in_force(
            provision_ids, effective_date, knowledge_base=knowledge_base
        )

    async def topics(self, *, knowledge_base: UUID) -> list[Topic]:
        return [
            Topic(t.topic_id, t.label, t.description, ())
            for t in await self._graph.topics(knowledge_base=knowledge_base)
        ]


class _DownEmbeddings:
    """An embedding model that is unavailable, for the topic-lookup set-up."""

    async def embed(self, texts: list[str]) -> list[Vector]:
        raise EmbeddingUnavailableError("disabled for the evaluation")


@dataclass(frozen=True, slots=True)
class Question:
    """One question in one language."""

    intent: str
    language: str
    text: str
    day: date
    expected: tuple[str, ...]


def _questions() -> list[Question]:
    data = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    found = []
    for group, items in (("in_scope", data["intents"]), ("out_of_scope", data["out_of_scope"])):
        for item in items:
            expected = tuple(item.get("expected", ())) if group == "in_scope" else ()
            day = tax_year_end(item["tax_year"])
            for language in LANGUAGES:
                found.append(
                    Question(item["id"], language, item["variants"][language], day, expected)
                )
    return found


def _score(question: Question, returned: list[ProvisionVersion]) -> dict[str, Any]:
    ids = [version.version_id for version in returned]
    expected = set(question.expected)
    first = next((rank for rank, i in enumerate(ids, start=1) if i in expected), None)
    return {
        "returned": ids,
        "recall": len(expected & set(ids)) / len(expected) if expected else None,
        "all_found": expected <= set(ids) if expected else None,
        "reciprocal_rank": (1 / first if first else 0.0) if expected else None,
        "precision": (len(expected & set(ids)) / len(ids) if ids else 0.0) if expected else None,
        "version_correct": sum(v.in_force_on(question.day) for v in returned) / len(returned)
        if returned
        else None,
        "rejected": not ids if not expected else None,
    }


def _mean(values: Sequence[float | bool | None]) -> float | None:
    present = [float(v) for v in values if v is not None]
    return round(sum(present) / len(present), 3) if present else None


def _summary(results: list[tuple[Question, dict[str, Any]]]) -> dict[str, Any]:
    def metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "recall": _mean([r["recall"] for r in rows]),
            "all_found": _mean([r["all_found"] for r in rows]),
            "mrr": _mean([r["reciprocal_rank"] for r in rows]),
            "precision": _mean([r["precision"] for r in rows]),
            "version_correct": _mean([r["version_correct"] for r in rows]),
            "out_of_scope_rejected": _mean([r["rejected"] for r in rows]),
        }

    by_language = {
        language: metrics([row for q, row in results if q.language == language])
        for language in LANGUAGES
    }
    intents = sorted({q.intent for q, _ in results if q.expected})
    sets = {
        intent: [frozenset(row["returned"]) for q, row in results if q.intent == intent]
        for intent in intents
    }
    found_everywhere = {
        intent: all(row["all_found"] for q, row in results if q.intent == intent)
        for intent in intents
    }
    return {
        "overall": metrics([row for _, row in results]),
        "by_language": by_language,
        "same_set_in_all_languages": round(
            sum(len(set(s)) == 1 for s in sets.values()) / len(intents), 3
        ),
        "expected_found_in_all_languages": round(sum(found_everywhere.values()) / len(intents), 3),
    }


async def _index(
    corpus: Corpus, embeddings: LocalEmbeddingService, qdrant_url: str, neo4j_uri: str
) -> tuple[QdrantVectorIndex, Neo4jKnowledgeGraph, UUID]:
    vectors = QdrantVectorIndex(qdrant_url)
    graph = Neo4jKnowledgeGraph(neo4j_uri, "neo4j", NEO4J_TEST_PASSWORD)
    knowledge_base = uuid4()
    versions, topics = corpus.versions, corpus.topics
    embedded = await embeddings.embed(
        [version_text(v) for v in versions] + [topic_text(t) for t in topics]
    )
    await vectors.create(knowledge_base, len(embedded[0]))
    await vectors.add_versions(
        knowledge_base, list(zip(versions, embedded[: len(versions)], strict=True))
    )
    await vectors.add_topics(
        knowledge_base, list(zip(topics, embedded[len(versions) :], strict=True))
    )
    provisions: Sequence[Provision] = corpus.provisions
    await graph.write(knowledge_base, topics, provisions)
    return vectors, graph, knowledge_base


async def evaluate(qdrant_url: str, neo4j_uri: str) -> dict[str, Any]:
    """Index the corpus, run every set-up on every question, and summarise."""
    corpus = load_corpus(CORPUS_FILE.read_bytes())
    embeddings = LocalEmbeddingService(max_sequence_tokens=PROVISION_SEQUENCE_TOKENS)
    vectors, graph, kb = await _index(corpus, embeddings, qdrant_url, neo4j_uri)

    def retriever(chosen: EvidenceRetriever) -> Retrieve:
        async def run(text: str, day: date) -> list[ProvisionVersion]:
            found = await chosen.retrieve(EvidenceQuery(text, day, kb))
            return [item.provision for item in found.evidence]

        return run

    async def plain(text: str, day: date) -> list[ProvisionVersion]:
        (vector,) = await embeddings.embed([text])
        chunks = await vectors.search(
            vector, top_k=DEFAULT_TOP_K, effective_date=None, knowledge_base=kb
        )
        return [chunk.version for chunk in chunks]

    setups: dict[str, Retrieve] = {
        "plain_rag": plain,
        "dated_vector": retriever(EvidenceRetriever(embeddings, vectors, _DownGraph())),
        "graph_no_aliases": retriever(EvidenceRetriever(embeddings, vectors, _NoAliasGraph(graph))),
        "graph_enhanced": retriever(EvidenceRetriever(embeddings, vectors, graph)),
        "topic_lookup": retriever(EvidenceRetriever(_DownEmbeddings(), vectors, graph)),
    }
    questions = _questions()
    report: dict[str, Any] = {"questions": len(questions), "top_k": DEFAULT_TOP_K, "setups": {}}
    for name, run in setups.items():
        results = []
        started = time.perf_counter()
        for question in questions:
            results.append((question, _score(question, await run(question.text, question.day))))
        seconds = time.perf_counter() - started
        report["setups"][name] = {
            **_summary(results),
            "ms_per_question": round(1000 * seconds / len(questions), 1),
            "misses": [
                {"intent": q.intent, "language": q.language, "returned": row["returned"]}
                for q, row in results
                if (q.expected and not row["all_found"]) or (not q.expected and row["returned"])
            ],
        }
    demo = json.loads(DEMO_QUESTIONS.read_text(encoding="utf-8"))["unsupported"]
    unsupported = await setups["graph_enhanced"](
        demo["variants"]["EN"], tax_year_end(demo["tax_year"])
    )
    report["demo_unsupported_question_returns"] = [v.version_id for v in unsupported]
    await graph.close()
    await vectors.close()
    return report


def _markdown(report: dict[str, Any]) -> str:
    rows = [
        "| Set-up | Language | Recall | All found | MRR | Precision | Version-correct "
        "| Out of scope rejected |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, setup in report["setups"].items():
        for language, m in [*setup["by_language"].items(), ("all", setup["overall"])]:
            rows.append(
                f"| {name} | {language} | {m['recall']} | {m['all_found']} | {m['mrr']} "
                f"| {m['precision']} | {m['version_correct']} | {m['out_of_scope_rejected']} |"
            )
    return "\n".join(rows)


def main() -> None:
    """Start the stores, evaluate, save the JSON and print the table."""
    with (
        QdrantContainer(QDRANT_IMAGE) as qdrant,
        Neo4jContainer(NEO4J_IMAGE, password=NEO4J_TEST_PASSWORD) as neo4j,
    ):
        report = asyncio.run(
            evaluate(f"http://{qdrant.rest_host_address}", neo4j.get_connection_url())
        )
    OUTPUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sys.stdout.write(_markdown(report) + "\n")


if __name__ == "__main__":
    main()
