"""The real corpus loaded into in-memory stores, with one vector axis per version and topic.

Axis 0 is background. A query built with ``query({"ITO2001-S12-SALARY": 0.6})``
then has cosine similarity exactly 0.6 to section 12 and 0 to everything not
named, so tests can state precisely what each route scores.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

from finbot.interfaces.embedding_service import Vector
from finbot.services.retrieval.corpus import Corpus, load_corpus
from finbot.services.retrieval.retriever import EvidenceRetriever
from tests.fakes.knowledge_stores import (
    InMemoryKnowledgeGraph,
    InMemoryVectorIndex,
    ScriptedEmbeddings,
)

CORPUS_FILE = Path(__file__).resolve().parents[4] / "corpus" / "income_tax_ordinance_2001.json"
CORPUS: Corpus = load_corpus(CORPUS_FILE.read_bytes())
AXES = (
    ["background"] + [v.version_id for v in CORPUS.versions] + [t.topic_id for t in CORPUS.topics]
)
DIMENSION = len(AXES)


def axis(name: str) -> Vector:
    vector = [0.0] * DIMENSION
    vector[AXES.index(name)] = 1.0
    return tuple(vector)


def query(weights: dict[str, float]) -> Vector:
    """A unit vector whose cosine with each named axis is its weight."""
    vector = [0.0] * DIMENSION
    for name, weight in weights.items():
        vector[AXES.index(name)] = weight
    vector[0] = math.sqrt(max(0.0, 1 - sum(w * w for w in weights.values())))
    return tuple(vector)


@dataclass
class Stores:
    knowledge_base: UUID
    embeddings: ScriptedEmbeddings
    vectors: InMemoryVectorIndex
    graph: InMemoryKnowledgeGraph

    @property
    def retriever(self) -> EvidenceRetriever:
        return EvidenceRetriever(self.embeddings, self.vectors, self.graph)

    def ask(self, text: str, weights: dict[str, float]) -> str:
        self.embeddings.vectors[text] = query(weights)
        return text


async def loaded_stores() -> Stores:
    knowledge_base = uuid4()
    vectors, graph = InMemoryVectorIndex(), InMemoryKnowledgeGraph()
    await vectors.create(knowledge_base, DIMENSION)
    await vectors.add_versions(knowledge_base, [(v, axis(v.version_id)) for v in CORPUS.versions])
    await vectors.add_topics(knowledge_base, [(t, axis(t.topic_id)) for t in CORPUS.topics])
    await graph.write(knowledge_base, CORPUS.topics, CORPUS.provisions)
    return Stores(knowledge_base, ScriptedEmbeddings(dimension=DIMENSION), vectors, graph)
