from __future__ import annotations

from dataclasses import replace
from datetime import date
from uuid import uuid4

from finbot.domain.enums import EvidenceRoute
from finbot.domain.models.knowledge_base import evidence_id_for
from finbot.services.retrieval.evidence_assembler import EvidencePool
from tests.unit.services.retrieval.knowledge_base import CORPUS

VERSIONS = {version.version_id: version for version in CORPUS.versions}
DAY = date(2026, 6, 30)


def test_a_version_found_by_several_routes_keeps_its_best_score_and_every_route() -> None:
    pool = EvidencePool(DAY)
    table = VERSIONS["ITO2001-SCH1-P1-DIV1-CL2-TY2026"]

    pool.add(table, 0.55, EvidenceRoute.VECTOR)
    pool.add(table, 0.61, EvidenceRoute.CROSS_REFERENCE, cited_by="ITO2001-S149")
    pool.add(table, 0.52, EvidenceRoute.TOPIC)
    knowledge_base = uuid4()
    (item,) = pool.assemble(knowledge_base=knowledge_base, top_k=5, floor=0.5)

    assert item.score == 0.61
    assert item.routes == (
        EvidenceRoute.VECTOR,
        EvidenceRoute.TOPIC,
        EvidenceRoute.CROSS_REFERENCE,
    )
    assert item.cited_by == ("ITO2001-S149",)
    assert item.evidence_id == evidence_id_for(knowledge_base, table.version_id)


def test_a_version_not_in_force_on_the_date_is_refused() -> None:
    pool = EvidencePool(DAY)

    pool.add(VERSIONS["ITO2001-SCH1-P1-DIV1-CL2-TY2027"], 0.9, EvidenceRoute.VECTOR)

    assert pool.refused == 1
    assert pool.assemble(knowledge_base=uuid4(), top_k=5, floor=0.0) == ()


def test_one_version_per_provision_is_returned() -> None:
    pool = EvidencePool(DAY)
    section = VERSIONS["ITO2001-S12-SALARY"]
    impostor = replace(section, version_id="ITO2001-S12-SALARY-COPY")

    pool.add(section, 0.7, EvidenceRoute.VECTOR)
    pool.add(impostor, 0.6, EvidenceRoute.VECTOR)

    assert [
        e.provision.version_id for e in pool.assemble(knowledge_base=uuid4(), top_k=5, floor=0)
    ] == ["ITO2001-S12-SALARY"]


def test_seeds_are_the_best_score_per_provision_at_or_above_the_floor() -> None:
    pool = EvidencePool(DAY)
    pool.add(VERSIONS["ITO2001-S12-SALARY"], 0.7, EvidenceRoute.VECTOR)
    pool.add(VERSIONS["ITO2001-S9-TAXABLE-INCOME"], 0.4, EvidenceRoute.VECTOR)

    assert pool.seeds(0.5) == {"ITO2001-S12": 0.7}
    assert "ITO2001-S12-SALARY" in pool
    assert "ITO2001-S149-1-SALARY-WITHHOLDING" not in pool
