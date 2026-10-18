"""The retriever over the real corpus, with synthetic vectors whose similarities are exact.

Question texts here name no topic alias unless a test says so, so the only
signals are the similarities each test sets.
"""

from __future__ import annotations

from datetime import date

import pytest

from finbot.domain.enums import EvidenceRoute, RetrievalMode
from finbot.services.retrieval.retriever import (
    EvidenceQuery,
    EvidenceSet,
    RetrievalUnavailableError,
)
from tests.unit.services.retrieval.knowledge_base import Stores, loaded_stores

TY2026 = date(2026, 6, 30)
TY2027 = date(2027, 6, 30)
S12 = "ITO2001-S12-SALARY"
S149 = "ITO2001-S149-1-SALARY-WITHHOLDING"
TABLE_2026 = "ITO2001-SCH1-P1-DIV1-CL2-TY2026"
TABLE_2027 = "ITO2001-SCH1-P1-DIV1-CL2-TY2027"
SURCHARGE_2027 = "ITO2001-S4AB-SURCHARGE-TY2027"
DIRECT = {S149: 0.53, "salary_withholding": 0.52, S12: 0.52, "salary_income": 0.38}


@pytest.fixture
async def stores() -> Stores:
    return await loaded_stores()


async def _retrieve(stores: Stores, text: str, day: date, *, top_k: int = 5) -> EvidenceSet:
    return await stores.retriever.retrieve(
        EvidenceQuery(text, day, stores.knowledge_base, top_k=top_k)
    )


def _ids(found: EvidenceSet) -> list[str]:
    return [item.provision.version_id for item in found.evidence]


async def test_direct_matches_come_first_and_what_they_cite_follows(stores: Stores) -> None:
    text = stores.ask("q-direct", DIRECT)

    found = await _retrieve(stores, text, TY2026)

    assert found.mode is RetrievalMode.FULL
    assert _ids(found)[:2] == [S149, S12]
    assert EvidenceRoute.VECTOR in found.evidence[0].routes
    assert EvidenceRoute.TOPIC in found.evidence[0].routes
    for item in found.evidence[2:]:
        assert item.routes == (EvidenceRoute.CROSS_REFERENCE,)
        assert set(item.cited_by) <= {"ITO2001-S149", "ITO2001-S12"}
    assert all(item.provision.in_force_on(TY2026) for item in found.evidence)


async def test_citations_resolve_to_the_version_in_force_on_the_date(stores: Stores) -> None:
    text = stores.ask("q-cites", {S149: 0.6, "salary_withholding": 0.5})

    ty2026 = await _retrieve(stores, text, TY2026, top_k=10)
    ty2027 = await _retrieve(stores, text, TY2027, top_k=10)

    assert TABLE_2026 in _ids(ty2026)
    assert TABLE_2027 not in _ids(ty2026)
    assert TABLE_2027 in _ids(ty2027)
    assert TABLE_2026 not in _ids(ty2027)
    table = next(item for item in ty2027.evidence if item.provision.version_id == TABLE_2027)
    assert table.cited_by == ("ITO2001-S149",)


async def test_an_amended_version_says_what_it_replaced(stores: Stores) -> None:
    text = stores.ask("q-table", {TABLE_2027: 0.7, "salaried_individual_rates": 0.6})

    found = await _retrieve(stores, text, TY2027)

    assert _ids(found)[0] == TABLE_2027
    assert found.evidence[0].provision.amendment_note == (
        "Text as amended by the Finance Act, 2026, in force from 2026-07-01;"
        f" it replaces {TABLE_2026}."
    )


async def test_a_provision_under_a_close_topic_is_returned_though_its_text_is_not(
    stores: Stores,
) -> None:
    # Section 12 keeps the question in scope; the surcharge is close only by topic.
    text = stores.ask("q-topic", {"surcharge": 0.8, SURCHARGE_2027: 0.3, S12: 0.46})

    found = await _retrieve(stores, text, TY2027)

    surcharge = next(e for e in found.evidence if e.provision.version_id == SURCHARGE_2027)
    assert surcharge.routes == (EvidenceRoute.TOPIC,)


async def test_a_topic_named_in_the_question_counts_even_with_no_close_similarity(
    stores: Stores,
) -> None:
    text = stores.ask("Is a surcharge due on my pay?", {SURCHARGE_2027: 0.3})

    found = await _retrieve(stores, text, TY2027)

    assert _ids(found)[0] == SURCHARGE_2027
    assert found.mode is RetrievalMode.FULL


async def test_nothing_relevant_returns_an_empty_set(stores: Stores) -> None:
    text = stores.ask("the capital of France", {S12: 0.4, "salary_income": 0.4})

    found = await _retrieve(stores, text, TY2026)

    assert found == EvidenceSet((), RetrievalMode.FULL)


async def test_fewer_relevant_results_than_asked_for_are_not_padded(stores: Stores) -> None:
    text = stores.ask("q-alone", {S12: 0.85, "salary_income": 0.4})

    found = await _retrieve(stores, text, TY2026, top_k=10)

    # Section 12 on its wording, and section 11, which it cites; nothing else qualifies.
    assert _ids(found) == [S12, "ITO2001-S11-HEADS-OF-INCOME"]


async def test_top_k_limits_the_set_and_must_be_positive(stores: Stores) -> None:
    text = stores.ask("q-direct", DIRECT)

    found = await _retrieve(stores, text, TY2026, top_k=1)

    assert _ids(found) == [S149]
    with pytest.raises(ValueError, match="top_k"):
        await _retrieve(stores, text, TY2026, top_k=0)


async def test_the_same_question_always_gives_the_same_evidence(stores: Stores) -> None:
    text = stores.ask("q-direct", DIRECT)

    assert await _retrieve(stores, text, TY2026) == await _retrieve(stores, text, TY2026)


async def test_without_the_graph_similarity_alone_is_used_and_marked(stores: Stores) -> None:
    stores.graph.fail = True
    text = stores.ask("q-direct", DIRECT)

    ty2026 = await _retrieve(stores, text, TY2026)
    ty2027 = await _retrieve(stores, text, TY2027)

    assert ty2026.mode is RetrievalMode.DEGRADED_NO_GRAPH
    assert _ids(ty2026) == [S149, S12]
    assert all(item.routes == (EvidenceRoute.VECTOR,) for item in ty2026.evidence)
    # Dates still filter, from the dates stored with each indexed version.
    assert stores.vectors.searches[-1] == TY2027
    assert all(item.provision.in_force_on(TY2027) for item in ty2027.evidence)


async def test_without_the_graph_an_unrelated_question_finds_nothing(stores: Stores) -> None:
    stores.graph.fail = True
    text = stores.ask("q-far", {S12: 0.3})

    assert await _retrieve(stores, text, TY2026) == EvidenceSet((), RetrievalMode.DEGRADED_NO_GRAPH)


@pytest.mark.parametrize("down", ["index", "model"])
async def test_without_vectors_topics_named_in_the_question_are_traversed(
    stores: Stores, down: str
) -> None:
    if down == "index":
        stores.vectors.fail = True
    else:
        stores.embeddings.fail = True

    found = await _retrieve(stores, "Who deducts tax from my salary?", TY2027)

    assert found.mode is RetrievalMode.DEGRADED_NO_VECTOR
    assert {S12, S149} <= set(_ids(found))
    assert all(item.provision.in_force_on(TY2027) for item in found.evidence)
    assert len(found.evidence) == 5


async def test_without_vectors_a_topic_passed_by_the_caller_is_used(stores: Stores) -> None:
    stores.vectors.fail = True

    found = await stores.retriever.retrieve(
        EvidenceQuery(
            "a question naming nothing", TY2027, stores.knowledge_base, topics=("surcharge",)
        )
    )

    assert _ids(found)[0] == SURCHARGE_2027


async def test_an_unknown_topic_from_the_caller_is_ignored(stores: Stores) -> None:
    stores.vectors.fail = True

    found = await stores.retriever.retrieve(
        EvidenceQuery("a question naming nothing", TY2027, stores.knowledge_base, topics=("nope",))
    )

    assert found == EvidenceSet((), RetrievalMode.DEGRADED_NO_VECTOR)


async def test_without_vectors_a_question_naming_no_topic_finds_nothing(stores: Stores) -> None:
    stores.vectors.fail = True

    found = await _retrieve(stores, "What is the capital of France?", TY2027)

    assert found == EvidenceSet((), RetrievalMode.DEGRADED_NO_VECTOR)


async def test_an_index_from_another_model_is_treated_as_down(stores: Stores) -> None:
    found = await stores.retriever.retrieve(
        EvidenceQuery(
            "Who deducts tax from my salary?",
            TY2027,
            stores.knowledge_base,
            vectors_comparable=False,
        )
    )

    assert found.mode is RetrievalMode.DEGRADED_NO_VECTOR
    assert stores.embeddings.calls == []


async def test_with_both_stores_down_retrieval_is_unavailable(stores: Stores) -> None:
    stores.vectors.fail = True
    stores.graph.fail = True

    with pytest.raises(RetrievalUnavailableError):
        await _retrieve(stores, "Who deducts tax from my salary?", TY2027)


async def test_only_the_masked_question_is_embedded(stores: Stores) -> None:
    text = stores.ask("tax on [NAME]'s pay", {S12: 0.9})

    await _retrieve(stores, text, TY2026)

    assert stores.embeddings.calls == [["tax on [NAME]'s pay"]]
