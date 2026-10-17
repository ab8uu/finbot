from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest

from finbot.domain.enums import KnowledgeBaseStatus
from finbot.orchestration.knowledge_base_publisher import (
    KnowledgeBasePublisher,
    PublicationError,
    PublishAction,
)
from finbot.services.retrieval.corpus import Corpus, load_corpus
from tests.fakes.collaborators import FakeClock
from tests.fakes.in_memory_unit_of_work import InMemoryStore, InMemoryUnitOfWork
from tests.fakes.knowledge_stores import (
    InMemoryKnowledgeGraph,
    InMemoryVectorIndex,
    ScriptedEmbeddings,
)
from tests.unit.services.retrieval.knowledge_base import CORPUS, CORPUS_FILE

NOW = datetime(2026, 10, 17, 9, 0, tzinfo=UTC)
MODEL = "scripted@1"


class _Harness:
    def __init__(self) -> None:
        self.store = InMemoryStore()
        self.embeddings = ScriptedEmbeddings(dimension=4)
        self.vectors = InMemoryVectorIndex()
        self.graph = InMemoryKnowledgeGraph()
        self.clock = FakeClock(NOW)
        self.publisher = KnowledgeBasePublisher(
            lambda: InMemoryUnitOfWork(self.store),
            self.embeddings,
            self.vectors,
            self.graph,
            self.clock,
            embedding_model=MODEL,
        )

    def versions(self) -> list[KnowledgeBaseStatus]:
        return [
            v.status
            for v in sorted(
                self.store.state.knowledge_base.versions.values(), key=lambda v: v.created_at
            )
        ]


def _edited_corpus() -> Corpus:
    data = json.loads(CORPUS_FILE.read_bytes())
    data["label"] += " (edited)"
    return load_corpus(json.dumps(data).encode("utf-8"))


async def test_the_first_publication_writes_both_stores_and_activates_the_version() -> None:
    harness = _Harness()

    result = await harness.publisher.publish(CORPUS)

    assert result.action is PublishAction.PUBLISHED
    version = result.version
    assert version.status is KnowledgeBaseStatus.ACTIVE
    assert (version.coverage_start, version.coverage_end) == (
        CORPUS.coverage_start,
        CORPUS.coverage_end,
    )
    assert await harness.vectors.count(version.version_id) == len(CORPUS.versions) + len(
        CORPUS.topics
    )
    assert await harness.graph.count(version.version_id) == len(CORPUS.versions)
    assert harness.store.audit_actions() == ["knowledge_base.published"]
    (texts,) = harness.embeddings.calls
    assert len(texts) == len(CORPUS.versions) + len(CORPUS.topics)


async def test_publishing_the_same_corpus_again_changes_nothing() -> None:
    harness = _Harness()
    first = await harness.publisher.publish(CORPUS)

    again = await harness.publisher.publish(CORPUS)

    assert again.action is PublishAction.UNCHANGED
    assert again.version == first.version
    assert len(harness.embeddings.calls) == 1
    assert harness.versions() == [KnowledgeBaseStatus.ACTIVE]


async def test_a_store_that_lost_the_active_version_is_rewritten_under_the_same_id() -> None:
    harness = _Harness()
    first = await harness.publisher.publish(CORPUS)
    await harness.vectors.drop(first.version.version_id)

    repaired = await harness.publisher.publish(CORPUS)

    assert repaired.action is PublishAction.REPAIRED
    assert repaired.version.version_id == first.version.version_id
    assert await harness.vectors.count(first.version.version_id) > 0


async def test_a_changed_corpus_becomes_a_new_version_and_retires_the_old() -> None:
    harness = _Harness()
    first = await harness.publisher.publish(CORPUS)
    harness.clock.advance(timedelta(days=1))

    second = await harness.publisher.publish(_edited_corpus())

    assert second.action is PublishAction.PUBLISHED
    assert second.version.version_id != first.version.version_id
    assert harness.versions() == [KnowledgeBaseStatus.RETIRED, KnowledgeBaseStatus.ACTIVE]
    audit = harness.store.state.audit[-1]
    assert audit.details["retired_version"] == str(first.version.version_id)


async def test_a_failed_publication_leaves_a_draft_that_the_next_run_completes() -> None:
    harness = _Harness()
    harness.graph.fail = True

    with pytest.raises(Exception, match="simulated outage"):
        await harness.publisher.publish(CORPUS)

    assert harness.versions() == [KnowledgeBaseStatus.DRAFT]
    harness.graph.fail = False
    result = await harness.publisher.publish(CORPUS)
    assert result.action is PublishAction.PUBLISHED
    assert harness.versions() == [KnowledgeBaseStatus.ACTIVE]


async def test_a_version_the_stores_do_not_hold_is_never_activated() -> None:
    harness = _Harness()

    async def short_count(knowledge_base: object) -> int:
        return 0

    harness.graph.count = short_count  # type: ignore[method-assign]

    with pytest.raises(PublicationError):
        await harness.publisher.publish(CORPUS)

    assert harness.versions() == [KnowledgeBaseStatus.DRAFT]
    assert harness.store.audit_actions() == []


async def test_a_new_embedding_model_needs_a_new_version() -> None:
    harness = _Harness()
    first = await harness.publisher.publish(CORPUS)
    harness.clock.advance(timedelta(days=1))
    other = KnowledgeBasePublisher(
        lambda: InMemoryUnitOfWork(harness.store),
        harness.embeddings,
        harness.vectors,
        harness.graph,
        harness.clock,
        embedding_model="fine-tuned@2",
    )

    second = await other.publish(CORPUS)

    assert second.action is PublishAction.PUBLISHED
    assert second.version.version_id != first.version.version_id
    assert second.version.embedding_model == "fine-tuned@2"
    assert harness.versions() == [KnowledgeBaseStatus.RETIRED, KnowledgeBaseStatus.ACTIVE]
