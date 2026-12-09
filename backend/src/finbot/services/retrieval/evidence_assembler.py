from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from uuid import UUID

from finbot.domain.enums import EvidenceRoute
from finbot.domain.models.knowledge_base import ProvisionVersion, RetrievedEvidence, evidence_id_for

RRF_K = 5
CROSS_REFERENCE_WEIGHT = 0.5
_ROUTE_ORDER = tuple(EvidenceRoute)


@dataclass
class _Candidate:
    version: ProvisionVersion
    similarity_rank: int | None = None
    topic_rank: int | None = None
    citation_rank: int | None = None
    routes: set[EvidenceRoute] = field(default_factory=set)
    cited_by: set[str] = field(default_factory=set)

    def score(self, *, with_citations: bool = True) -> float:
        total = 0.0
        if self.similarity_rank is not None:
            total += 1 / (RRF_K + self.similarity_rank)
        if self.topic_rank is not None:
            total += 1 / (RRF_K + self.topic_rank)
        if with_citations and self.citation_rank is not None:
            total += CROSS_REFERENCE_WEIGHT / (RRF_K + self.citation_rank)
        return total


class EvidencePool:
    def __init__(self, effective_date: date) -> None:
        self._day = effective_date
        self._candidates: dict[str, _Candidate] = {}
        self.refused = 0

    def _candidate(self, version: ProvisionVersion) -> _Candidate | None:
        if not version.in_force_on(self._day):
            self.refused += 1
            return None
        return self._candidates.setdefault(version.version_id, _Candidate(version))

    def rank_by_similarity(self, version: ProvisionVersion, rank: int, *, relevant: bool) -> None:
        candidate = self._candidate(version)
        if candidate is None:
            return
        candidate.similarity_rank = rank
        if relevant:
            candidate.routes.add(EvidenceRoute.VECTOR)

    def rank_by_topic(self, version: ProvisionVersion, rank: int, *, relevant: bool) -> None:
        candidate = self._candidate(version)
        if candidate is None:
            return
        if candidate.topic_rank is None or rank < candidate.topic_rank:
            candidate.topic_rank = rank
        if relevant:
            candidate.routes.add(EvidenceRoute.TOPIC)

    def cite(self, version: ProvisionVersion, rank: int, *, cited_by: str) -> None:
        candidate = self._candidate(version)
        if candidate is None:
            return
        if candidate.citation_rank is None or rank < candidate.citation_rank:
            candidate.citation_rank = rank
        candidate.routes.add(EvidenceRoute.CROSS_REFERENCE)
        candidate.cited_by.add(cited_by)

    def has_similarity(self, version_id: str) -> bool:
        candidate = self._candidates.get(version_id)
        return candidate is not None and candidate.similarity_rank is not None

    def seeds(self, count: int) -> list[str]:
        ranked = sorted(self._admitted(), key=lambda c: _order(c, with_citations=False))
        return list(dict.fromkeys(c.version.provision_id for c in ranked))[:count]

    def assemble(self, *, knowledge_base: UUID, top_k: int) -> tuple[RetrievedEvidence, ...]:
        best: dict[str, _Candidate] = {}
        for candidate in sorted(self._admitted(), key=_order):
            best.setdefault(candidate.version.provision_id, candidate)
        kept = sorted(best.values(), key=_order)[:top_k]
        return tuple(
            RetrievedEvidence(
                evidence_id=evidence_id_for(knowledge_base, c.version.version_id),
                knowledge_base_version_id=knowledge_base,
                provision=c.version,
                score=round(c.score(), 4),
                routes=tuple(route for route in _ROUTE_ORDER if route in c.routes),
                cited_by=tuple(sorted(c.cited_by)),
            )
            for c in kept
        )

    def _admitted(self) -> list[_Candidate]:
        return [c for c in self._candidates.values() if c.routes]


def _order(candidate: _Candidate, *, with_citations: bool = True) -> tuple[float, str]:
    return (-candidate.score(with_citations=with_citations), candidate.version.version_id)
