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


@pytest.fixture
async def stores() -> Stores:
    return await loaded_stores()


async def _retrieve(stores: Stores, text: str, day: date, *, top_k: int = 5) -> EvidenceSet:
    return await stores.retriever.retrieve(
        EvidenceQuery(text, day, stores.knowledge_base, top_k=top_k)
    )


def _ids(found: EvidenceSet) -> list[str]:
    return [item.provision.version_id for item in found.evidence]


async def test_provisions_close_to_the_question_and_what_they_cite_are_returned(
    stores: Stores,
) -> None:
    text = stores.ask("salary tax", {S149: 0.7, S12: 0.6, TABLE_2026: 0.32})

    found = await _retrieve(stores, text, TY2026)

    assert found.mode is RetrievalMode.FULL
    assert _ids(found) == [S149, S12, TABLE_2026]
    table = found.evidence[2]
    assert table.routes == (EvidenceRoute.CROSS_REFERENCE,)
    assert table.cited_by == ("ITO2001-S149",)
    assert table.score == pytest.approx(0.5 * 0.7 + 0.5 * 0.32)
    assert found.evidence[0].routes == (EvidenceRoute.VECTOR,)


async def test_a_cited_provision_unrelated_to_the_question_is_left_out(stores: Stores) -> None:
    text = stores.ask("who deducts", {S149: 0.7})

    found = await _retrieve(stores, text, TY2026)

    # Section 149 cites sections 4AB, 61 and 63 and the table, none similar to the question.
    assert _ids(found) == [S149]


async def test_the_version_returned_is_the_one_in_force_on_the_date(stores: Stores) -> None:
    text = stores.ask("rates", {S149: 0.8, TABLE_2026: 0.3, TABLE_2027: 0.3})

    ty2026 = await _retrieve(stores, text, TY2026)
    ty2027 = await _retrieve(stores, text, TY2027)

    assert TABLE_2026 in _ids(ty2026)
    assert TABLE_2027 not in _ids(ty2026)
    assert TABLE_2027 in _ids(ty2027)
    assert TABLE_2026 not in _ids(ty2027)
    for found, day in ((ty2026, TY2026), (ty2027, TY2027)):
        assert all(item.provision.in_force_on(day) for item in found.evidence)


async def test_an_amended_version_says_what_it_replaced(stores: Stores) -> None:
    text = stores.ask("rates", {TABLE_2027: 0.9})

    found = await _retrieve(stores, text, TY2027)

    assert found.evidence[0].provision.amendment_note == (
        "Text as amended by the Finance Act, 2026, in force from 2026-07-01;"
        f" it replaces {TABLE_2026}."
    )


async def test_a_topic_close_to_the_question_brings_in_its_provisions(stores: Stores) -> None:
    text = stores.ask("surcharge", {"surcharge": 0.8, "ITO2001-S4AB-SURCHARGE-TY2027": 0.45})

    found = await _retrieve(stores, text, TY2027)

    assert _ids(found) == ["ITO2001-S4AB-SURCHARGE-TY2027"]
    assert found.evidence[0].routes == (EvidenceRoute.TOPIC,)
    assert found.evidence[0].score == pytest.approx(0.5 * 0.8 + 0.5 * 0.45)


async def test_nothing_relevant_returns_an_empty_set(stores: Stores) -> None:
    text = stores.ask("the capital of France", {S12: 0.2, "salary_income": 0.3})

    found = await _retrieve(stores, text, TY2026)

    assert found == EvidenceSet((), RetrievalMode.FULL)


async def test_fewer_relevant_results_than_asked_for_are_not_padded(stores: Stores) -> None:
    text = stores.ask("salary", {S12: 0.9})

    found = await _retrieve(stores, text, TY2026, top_k=10)

    assert _ids(found) == [S12]


async def test_top_k_limits_the_set_and_must_be_positive(stores: Stores) -> None:
    text = stores.ask("salary tax", {S149: 0.7, S12: 0.6, TABLE_2026: 0.32})

    found = await _retrieve(stores, text, TY2026, top_k=1)

    assert _ids(found) == [S149]
    with pytest.raises(ValueError, match="top_k"):
        await _retrieve(stores, text, TY2026, top_k=0)


async def test_the_same_question_always_gives_the_same_evidence(stores: Stores) -> None:
    text = stores.ask("salary tax", {S149: 0.6, S12: 0.6, TABLE_2026: 0.5})

    first = await _retrieve(stores, text, TY2026)
    again = await _retrieve(stores, text, TY2026)

    assert first == again
    # Equal scores are ordered by version id.
    assert _ids(first)[:2] == sorted([S12, S149])


async def test_without_the_graph_vector_results_alone_are_returned_and_marked(
    stores: Stores,
) -> None:
    stores.graph.fail = True
    text = stores.ask("salary tax", {S149: 0.7, S12: 0.6, TABLE_2026: 0.32})

    ty2026 = await _retrieve(stores, text, TY2026)
    ty2027 = await _retrieve(stores, text, TY2027)

    assert ty2026.mode is RetrievalMode.DEGRADED_NO_GRAPH
    assert _ids(ty2026) == [S149, S12]
    assert all(item.routes == (EvidenceRoute.VECTOR,) for item in ty2026.evidence)
    # Dates still filter, from the dates stored with each indexed version.
    assert stores.vectors.searches[-1] == TY2027
    assert all(item.provision.in_force_on(TY2027) for item in ty2027.evidence)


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
            "a question naming no topic", TY2027, stores.knowledge_base, topics=("surcharge",)
        )
    )

    assert _ids(found)[0] == "ITO2001-S4AB-SURCHARGE-TY2027"


async def test_without_vectors_a_question_naming_no_topic_finds_nothing(stores: Stores) -> None:
    stores.vectors.fail = True

    found = await _retrieve(stores, "What is the capital of France?", TY2027)

    assert found == EvidenceSet((), RetrievalMode.DEGRADED_NO_VECTOR)


async def test_with_both_stores_down_retrieval_is_unavailable(stores: Stores) -> None:
    stores.vectors.fail = True
    stores.graph.fail = True

    with pytest.raises(RetrievalUnavailableError):
        await _retrieve(stores, "Who deducts tax from my salary?", TY2027)


async def test_only_the_masked_question_is_embedded(stores: Stores) -> None:
    text = stores.ask("tax on [NAME]'s salary", {S12: 0.9})

    await _retrieve(stores, text, TY2026)

    assert stores.embeddings.calls == [["tax on [NAME]'s salary"]]
