"""UC-12 steps 5-6: merge what every route found, rank it once, and return the best.

A provision can be found more than once - by its own wording, through a
topic and by a citation. The pool keeps one candidate per provision version
with its rank on each route, and ranks them all together by reciprocal rank
fusion: each route contributes ``weight / (RRF_K + rank)``. Fusing ranks, not
raw similarities, matters here: BGE-M3's similarities run lower for Urdu and
lower again for Roman Urdu, so no single similarity cut-off means the same
thing in all three languages, but the order of the provisions does.

Three rules decide what is returned:

* only versions in force on the effective date are admitted at all - a
  version that is not is refused even if a store returned it, so the set is
  version-correct by construction (post-condition 1);
* only admitted candidates are ranked - one relevant on its own wording,
  under a topic the question is about, or cited by a top provision - so a
  short set is never padded with whatever came next (A3.5);
* ties are broken by version id, so the same inputs always give the same set.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from uuid import UUID

from finbot.domain.enums import EvidenceRoute
from finbot.domain.models.knowledge_base import ProvisionVersion, RetrievedEvidence, evidence_id_for

# Reciprocal rank fusion constant. Small, because the lists are short (tens of
# provisions) and the first few places are the ones that matter.
RRF_K = 5
# A citation is an indirect link: it counts half as much as being found directly.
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
    """Candidates for one retrieval, merged by provision version."""

    def __init__(self, effective_date: date) -> None:
        """Only versions in force on ``effective_date`` will be admitted."""
        self._day = effective_date
        self._candidates: dict[str, _Candidate] = {}
        self.refused = 0

    def _candidate(self, version: ProvisionVersion) -> _Candidate | None:
        if not version.in_force_on(self._day):
            self.refused += 1
            return None
        return self._candidates.setdefault(version.version_id, _Candidate(version))

    def rank_by_similarity(self, version: ProvisionVersion, rank: int, *, relevant: bool) -> None:
        """Its place among all provisions by similarity; ``relevant`` admits it on that alone."""
        candidate = self._candidate(version)
        if candidate is None:
            return
        candidate.similarity_rank = rank
        if relevant:
            candidate.routes.add(EvidenceRoute.VECTOR)

    def rank_by_topic(self, version: ProvisionVersion, rank: int, *, relevant: bool) -> None:
        """The place of its best topic; ``relevant`` when the question is about that topic."""
        candidate = self._candidate(version)
        if candidate is None:
            return
        if candidate.topic_rank is None or rank < candidate.topic_rank:
            candidate.topic_rank = rank
        if relevant:
            candidate.routes.add(EvidenceRoute.TOPIC)

    def cite(self, version: ProvisionVersion, rank: int, *, cited_by: str) -> None:
        """Admit a provision cited by the seed at ``rank``."""
        candidate = self._candidate(version)
        if candidate is None:
            return
        if candidate.citation_rank is None or rank < candidate.citation_rank:
            candidate.citation_rank = rank
        candidate.routes.add(EvidenceRoute.CROSS_REFERENCE)
        candidate.cited_by.add(cited_by)

    def has_similarity(self, version_id: str) -> bool:
        """True when this version's similarity rank is already known."""
        candidate = self._candidates.get(version_id)
        return candidate is not None and candidate.similarity_rank is not None

    def seeds(self, count: int) -> list[str]:
        """Provision ids of the best ``count`` admitted candidates, before citations count."""
        ranked = sorted(self._admitted(), key=lambda c: _order(c, with_citations=False))
        return list(dict.fromkeys(c.version.provision_id for c in ranked))[:count]

    def assemble(self, *, knowledge_base: UUID, top_k: int) -> tuple[RetrievedEvidence, ...]:
        """The best ``top_k`` admitted candidates, best first, one version per provision."""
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
