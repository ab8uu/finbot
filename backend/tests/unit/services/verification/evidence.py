"""Real corpus provisions as retrieved evidence, for drafting and verification tests."""

from __future__ import annotations

from uuid import UUID

from finbot.domain.enums import EvidenceRoute
from finbot.domain.models.knowledge_base import RetrievedEvidence, evidence_id_for
from tests.unit.services.retrieval.knowledge_base import CORPUS

KNOWLEDGE_BASE = UUID("00000000-0000-4000-8000-0000000000aa")
_VERSIONS = {version.version_id: version for version in CORPUS.versions}


def evidence(*version_ids: str) -> tuple[RetrievedEvidence, ...]:
    """The named provision versions as an evidence set, in that order."""
    return tuple(
        RetrievedEvidence(
            evidence_id=evidence_id_for(KNOWLEDGE_BASE, version_id),
            knowledge_base_version_id=KNOWLEDGE_BASE,
            provision=_VERSIONS[version_id],
            score=0.5,
            routes=(EvidenceRoute.VECTOR,),
        )
        for version_id in version_ids
    )


SALARY = evidence(
    "ITO2001-S149-1-SALARY-WITHHOLDING",
    "ITO2001-S12-SALARY",
    "ITO2001-SCH1-P1-DIV1-CL2-TY2026",
)
