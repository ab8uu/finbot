"""UC-12 steps 5-6: merge what every route found, rank it and keep only what is relevant.

A provision can be found more than once - by its own wording, through a
topic and by a citation. The pool keeps one candidate per provision version,
with its best score and every route that led to it, so the evidence can say
why each provision is there.

Three rules decide what is returned:

* only versions in force on the effective date are admitted at all - a
  version that is not is refused even if a store returned it, so the set is
  version-correct by construction (post-condition 1);
* nothing scoring below the relevance floor is returned, and fewer results
  than asked for are never padded with weaker ones (A3.5) - an empty set is
  the honest answer when nothing is relevant (E1.3);
* ties are broken by version id, so the same inputs always give the same set.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from uuid import UUID

from finbot.domain.enums import EvidenceRoute
from finbot.domain.models.knowledge_base import ProvisionVersion, RetrievedEvidence, evidence_id_for

_ROUTE_ORDER = tuple(EvidenceRoute)


@dataclass
class _Candidate:
    version: ProvisionVersion
    score: float = 0.0
    routes: set[EvidenceRoute] = field(default_factory=set)
    cited_by: set[str] = field(default_factory=set)


class EvidencePool:
    """Candidates for one retrieval, merged by provision version."""

    def __init__(self, effective_date: date) -> None:
        """Only versions in force on ``effective_date`` will be admitted."""
        self._day = effective_date
        self._candidates: dict[str, _Candidate] = {}
        self.refused = 0

    def add(
        self,
        version: ProvisionVersion,
        score: float,
        route: EvidenceRoute,
        *,
        cited_by: str | None = None,
    ) -> None:
        """Admit a candidate, or strengthen one already found by another route."""
        if not version.in_force_on(self._day):
            self.refused += 1
            return
        candidate = self._candidates.setdefault(version.version_id, _Candidate(version))
        candidate.score = max(candidate.score, score)
        candidate.routes.add(route)
        if cited_by is not None:
            candidate.cited_by.add(cited_by)

    def __contains__(self, version_id: object) -> bool:
        """True when this version is already a candidate."""
        return version_id in self._candidates

    def seeds(self, floor: float) -> dict[str, float]:
        """Best score per provision among candidates at or above ``floor``."""
        best: dict[str, float] = {}
        for candidate in self._candidates.values():
            if candidate.score >= floor:
                provision_id = candidate.version.provision_id
                best[provision_id] = max(best.get(provision_id, 0.0), candidate.score)
        return best

    def assemble(
        self, *, knowledge_base: UUID, top_k: int, floor: float
    ) -> tuple[RetrievedEvidence, ...]:
        """The best ``top_k`` candidates at or above ``floor``, best first."""
        by_provision: dict[str, _Candidate] = {}
        for candidate in self._candidates.values():
            current = by_provision.get(candidate.version.provision_id)
            if current is None or _rank(candidate) < _rank(current):
                by_provision[candidate.version.provision_id] = candidate
        kept = sorted((c for c in by_provision.values() if c.score >= floor), key=_rank)[:top_k]
        return tuple(
            RetrievedEvidence(
                evidence_id=evidence_id_for(knowledge_base, c.version.version_id),
                knowledge_base_version_id=knowledge_base,
                provision=c.version,
                score=round(c.score, 4),
                routes=tuple(route for route in _ROUTE_ORDER if route in c.routes),
                cited_by=tuple(sorted(c.cited_by)),
            )
            for c in kept
        )


def _rank(candidate: _Candidate) -> tuple[float, str]:
    return (-candidate.score, candidate.version.version_id)
