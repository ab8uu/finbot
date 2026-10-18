from __future__ import annotations

from dataclasses import replace
from datetime import date
from uuid import uuid4

import pytest

from finbot.domain.enums import EvidenceRoute
from finbot.domain.models.knowledge_base import evidence_id_for
from finbot.services.retrieval.evidence_assembler import (
    CROSS_REFERENCE_WEIGHT,
    RRF_K,
    EvidencePool,
)
from tests.unit.services.retrieval.knowledge_base import CORPUS

VERSIONS = {version.version_id: version for version in CORPUS.versions}
DAY = date(2026, 6, 30)
TABLE = VERSIONS["ITO2001-SCH1-P1-DIV1-CL2-TY2026"]
SALARY = VERSIONS["ITO2001-S12-SALARY"]


def test_a_version_found_by_every_route_fuses_its_ranks_and_keeps_every_route() -> None:
    pool = EvidencePool(DAY)
    knowledge_base = uuid4()

    pool.rank_by_similarity(TABLE, 2, relevant=True)
    pool.rank_by_topic(TABLE, 3, relevant=False)
    pool.rank_by_topic(TABLE, 1, relevant=True)
    pool.cite(TABLE, 1, cited_by="ITO2001-S149")
    (item,) = pool.assemble(knowledge_base=knowledge_base, top_k=5)

    assert item.score == pytest.approx(
        round(1 / (RRF_K + 2) + 1 / (RRF_K + 1) + CROSS_REFERENCE_WEIGHT / (RRF_K + 1), 4)
    )
    assert item.routes == (
        EvidenceRoute.VECTOR,
        EvidenceRoute.TOPIC,
        EvidenceRoute.CROSS_REFERENCE,
    )
    assert item.cited_by == ("ITO2001-S149",)
    assert item.evidence_id == evidence_id_for(knowledge_base, TABLE.version_id)


def test_a_version_with_no_relevant_route_is_ranked_but_not_returned() -> None:
    pool = EvidencePool(DAY)

    pool.rank_by_similarity(SALARY, 1, relevant=False)
    pool.rank_by_topic(SALARY, 1, relevant=False)

    assert pool.assemble(knowledge_base=uuid4(), top_k=5) == ()
    assert pool.seeds(3) == []


def test_a_version_not_in_force_on_the_date_is_refused() -> None:
    pool = EvidencePool(DAY)
    newer = VERSIONS["ITO2001-SCH1-P1-DIV1-CL2-TY2027"]

    pool.rank_by_similarity(newer, 1, relevant=True)
    pool.rank_by_topic(newer, 1, relevant=True)
    pool.cite(newer, 1, cited_by="ITO2001-S149")

    assert pool.refused == 3
    assert pool.assemble(knowledge_base=uuid4(), top_k=5) == ()


def test_one_version_per_provision_is_returned() -> None:
    pool = EvidencePool(DAY)
    impostor = replace(SALARY, version_id="ITO2001-S12-SALARY-COPY")

    pool.rank_by_similarity(SALARY, 1, relevant=True)
    pool.rank_by_similarity(impostor, 2, relevant=True)

    found = pool.assemble(knowledge_base=uuid4(), top_k=5)

    assert [e.provision.version_id for e in found] == ["ITO2001-S12-SALARY"]


def test_seeds_are_the_best_provisions_before_citations_count() -> None:
    pool = EvidencePool(DAY)
    pool.rank_by_similarity(SALARY, 2, relevant=True)
    pool.rank_by_similarity(TABLE, 1, relevant=True)
    pool.cite(SALARY, 1, cited_by="ITO2001-S13")

    assert pool.seeds(1) == ["ITO2001-SCH1-P1-DIV1-CL2"]
    assert pool.seeds(5) == ["ITO2001-SCH1-P1-DIV1-CL2", "ITO2001-S12"]
    assert pool.has_similarity("ITO2001-S12-SALARY")
    assert not pool.has_similarity("ITO2001-S149-1-SALARY-WITHHOLDING")
