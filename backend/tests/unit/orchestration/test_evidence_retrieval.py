from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import UUID, uuid4

import pytest

from finbot.domain.enums import (
    EffectiveDateSource,
    KnowledgeBaseStatus,
    RetrievalDeclineReason,
    RetrievalMode,
    RetrievalPurpose,
)
from finbot.domain.models.knowledge_base import KnowledgeBaseVersion
from finbot.orchestration.evidence_retrieval import (
    EvidenceRetrieval,
    RetrievalDeclinedError,
    RetrievalRequest,
)
from finbot.services.retrieval.retriever import RetrievalUnavailableError
from tests.fakes.collaborators import FakeClock
from tests.fakes.in_memory_unit_of_work import InMemoryStore, InMemoryUnitOfWork
from tests.unit.services.retrieval.knowledge_base import CORPUS, Stores, loaded_stores

NOW = datetime(2026, 10, 17, 9, 0, tzinfo=UTC)
USER = uuid4()
S12 = "ITO2001-S12-SALARY"
S149 = "ITO2001-S149-1-SALARY-WITHHOLDING"
MODEL = "scripted@1"


def _active(version_id: UUID) -> KnowledgeBaseVersion:
    return KnowledgeBaseVersion(
        version_id=version_id,
        label=CORPUS.label,
        status=KnowledgeBaseStatus.DRAFT,
        coverage_start=CORPUS.coverage_start,
        coverage_end=CORPUS.coverage_end,
        corpus_digest=CORPUS.digest,
        embedding_model=MODEL,
        provision_count=len(CORPUS.versions),
        created_at=NOW,
    ).activated(NOW)


@pytest.fixture
async def stores() -> Stores:
    return await loaded_stores()


def _service(
    stores: Stores, store: InMemoryStore, *, publish: bool = True, model: str = MODEL
) -> EvidenceRetrieval:
    if publish:
        version = _active(stores.knowledge_base)
        store.state.knowledge_base.versions[version.version_id] = version
    return EvidenceRetrieval(
        lambda: InMemoryUnitOfWork(store), stores.retriever, FakeClock(NOW), embedding_model=model
    )


def _request(text: str, **changes: object) -> RetrievalRequest:
    values: dict[str, object] = {
        "user_id": USER,
        "masked_query": text,
        "purpose": RetrievalPurpose.QUESTION,
    }
    values.update(changes)
    return RetrievalRequest(**values)  # type: ignore[arg-type]


async def test_a_retrieval_is_stored_and_audited_with_its_date_and_mode(stores: Stores) -> None:
    store = InMemoryStore()
    text = stores.ask(
        "q-pay", {S149: 0.6, "salary_withholding": 0.5, S12: 0.52, "salary_income": 0.4}
    )

    outcome = await _service(stores, store).retrieve(_request(text, selected_tax_year=2026))
    returned = [item.provision.version_id for item in outcome.evidence]

    assert outcome.effective_date.value == date(2026, 6, 30)
    assert outcome.effective_date.source is EffectiveDateSource.SELECTED_TAX_YEAR
    assert outcome.mode is RetrievalMode.FULL
    assert not outcome.must_escalate
    stored = store.state.knowledge_base.evidence
    assert returned[:2] == [S149, S12]
    assert {record.provision_version_id for record in stored.values()} == set(returned)
    assert all(record.snippet for record in stored.values())
    (entry,) = store.state.audit
    assert entry.action.value == "evidence.retrieved"
    assert entry.actor_id == USER
    assert entry.details == {
        "retrieval_id": str(outcome.retrieval_id),
        "purpose": "QUESTION",
        "knowledge_base_version": str(stores.knowledge_base),
        "effective_date": "2026-06-30",
        "effective_date_source": "SELECTED_TAX_YEAR",
        "retrieval_mode": "FULL",
        "top_k": 5,
        "evidence_ids": [str(item.evidence_id) for item in outcome.evidence],
        "provision_versions": returned,
    }


async def test_the_question_text_is_never_audited(stores: Stores) -> None:
    store = InMemoryStore()
    text = stores.ask("my salary at Zarnab Textile Mills", {S12: 0.9})

    await _service(stores, store).retrieve(_request(text))

    assert "Zarnab" not in repr(store.state.audit)


async def test_without_a_tax_year_the_current_one_is_used(stores: Stores) -> None:
    text = stores.ask("salary", {S12: 0.9})

    outcome = await _service(stores, InMemoryStore()).retrieve(_request(text))

    assert outcome.effective_date.value == date(2027, 6, 30)
    assert outcome.effective_date.source is EffectiveDateSource.CURRENT_TAX_YEAR


async def test_a_record_date_is_used_for_a_question_about_one_record(stores: Stores) -> None:
    text = stores.ask("salary", {S12: 0.9})

    outcome = await _service(stores, InMemoryStore()).retrieve(
        _request(text, record_date=date(2026, 3, 31), selected_tax_year=2027)
    )

    assert outcome.effective_date.value == date(2026, 3, 31)
    assert all(item.provision.in_force_on(date(2026, 3, 31)) for item in outcome.evidence)


async def test_nothing_relevant_is_recorded_and_must_be_escalated(stores: Stores) -> None:
    store = InMemoryStore()
    text = stores.ask("capital of France", {})

    outcome = await _service(stores, store).retrieve(_request(text))

    assert outcome.must_escalate
    assert store.state.knowledge_base.evidence == {}
    assert store.state.audit[0].details["evidence_ids"] == []


async def test_without_an_active_knowledge_base_retrieval_is_declined(stores: Stores) -> None:
    store = InMemoryStore()
    service = _service(stores, store, publish=False)

    with pytest.raises(RetrievalDeclinedError) as declined:
        await service.retrieve(_request("salary"))

    assert declined.value.reason is RetrievalDeclineReason.NO_ACTIVE_KNOWLEDGE_BASE
    (entry,) = store.state.audit
    assert entry.action.value == "evidence.retrieval_declined"
    assert entry.details["reason"] == "no_active_knowledge_base"
    assert entry.details["knowledge_base_version"] is None


@pytest.mark.parametrize("tax_year", [2025, 2028])
async def test_a_tax_year_the_corpus_does_not_cover_is_declined(
    stores: Stores, tax_year: int
) -> None:
    store = InMemoryStore()

    with pytest.raises(RetrievalDeclinedError) as declined:
        await _service(stores, store).retrieve(_request("salary", selected_tax_year=tax_year))

    assert declined.value.reason is RetrievalDeclineReason.DATE_OUTSIDE_COVERAGE
    assert declined.value.effective_date.value == date(tax_year, 6, 30)
    assert store.state.audit[0].details["effective_date"] == f"{tax_year}-06-30"
    assert store.state.knowledge_base.evidence == {}


async def test_a_degraded_retrieval_is_recorded_as_degraded(stores: Stores) -> None:
    store = InMemoryStore()
    stores.vectors.fail = True

    outcome = await _service(stores, store).retrieve(_request("Who deducts tax from my salary?"))

    assert outcome.mode is RetrievalMode.DEGRADED_NO_VECTOR
    assert store.state.audit[0].details["retrieval_mode"] == "DEGRADED_NO_VECTOR"


async def test_with_both_stores_down_nothing_is_recorded(stores: Stores) -> None:
    store = InMemoryStore()
    stores.vectors.fail = True
    stores.graph.fail = True

    with pytest.raises(RetrievalUnavailableError):
        await _service(stores, store).retrieve(_request("salary"))

    assert store.state.audit == []


async def test_an_index_embedded_by_another_model_is_not_searched(stores: Stores) -> None:
    store = InMemoryStore()
    text = stores.ask("Who deducts tax from my salary?", {S12: 0.9})

    outcome = await _service(stores, store, model="another/model@2").retrieve(_request(text))

    assert outcome.mode is RetrievalMode.DEGRADED_NO_VECTOR
    assert stores.embeddings.calls == []
