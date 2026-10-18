"""The tax-law knowledge base: provisions, their dated versions, and published versions of it.

A *provision* is a stable piece of law, such as section 149(1). A *provision
version* is its text as it stood over one period: when an amendment replaces
the text, a new version starts the day the amendment takes effect and the
old one ends the day before. The versions of one provision never overlap, so
exactly one (or none) is in force on any date - which is what makes a
retrieval "version-correct for the effective date" (UC-12 post-condition 1).

A *knowledge-base version* is one published snapshot of the curated corpus,
written to the vector index and the graph together. It states the dates it
covers: the corpus holds the law only for those tax years, so a question
about any other date has no knowledge base to answer it (UC-12 E4.1).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime
from uuid import UUID, uuid5

from finbot.domain.enums import EvidenceRoute, KnowledgeBaseStatus
from finbot.domain.tax_year import pakistan_date

# Fixed namespace: the same knowledge-base version and provision version always
# give the same evidence id, so citations to one provision are one row.
EVIDENCE_NAMESPACE = UUID("6f1d3c52-8a0e-4c8b-9a51-3b7e2f0d9c41")


@dataclass(frozen=True, slots=True)
class Amendment:
    """An act or SRO that changed the text of a provision."""

    amendment_id: str
    title: str
    effective_date: date


@dataclass(frozen=True, slots=True)
class Topic:
    """A theme provisions are indexed under; the graph's high-level keys.

    ``aliases`` are the words a question uses for the topic in English, Urdu
    and Roman Urdu. They drive the topic lookup used when the vector index is
    down (UC-12 E2.3).
    """

    topic_id: str
    label: str
    description: str
    aliases: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ProvisionVersion:
    """One provision's text over one period, with what is needed to cite it."""

    version_id: str
    provision_id: str
    source_title: str
    section_ref: str
    heading: str
    effective_from: date
    effective_to: date | None
    source_url: str
    text: str
    is_excerpt: bool = True
    amended_by: Amendment | None = None
    supersedes: str | None = None

    def in_force_on(self, day: date) -> bool:
        """True when ``day`` falls inside this version's period."""
        ends_after = self.effective_to is None or day <= self.effective_to
        return self.effective_from <= day and ends_after

    @property
    def amendment_note(self) -> str | None:
        """What A2.4 asks to be noted when an amendment produced this text."""
        if self.amended_by is None:
            return None
        note = (
            f"Text as amended by the {self.amended_by.title}, "
            f"in force from {self.amended_by.effective_date.isoformat()}"
        )
        if self.supersedes is not None:
            note += f"; it replaces {self.supersedes}"
        return note + "."


@dataclass(frozen=True, slots=True)
class Provision:
    """A stable piece of law, its dated versions, its topics and the provisions it cites."""

    provision_id: str
    heading: str
    topics: tuple[str, ...]
    cites: tuple[str, ...]
    versions: tuple[ProvisionVersion, ...]

    def version_on(self, day: date) -> ProvisionVersion | None:
        """The version in force on ``day``, if any."""
        return next((version for version in self.versions if version.in_force_on(day)), None)


@dataclass(frozen=True, slots=True)
class KnowledgeBaseVersion:
    """One published snapshot of the corpus (SRS class diagram, KnowledgeBaseVersion).

    ``effective_date`` is the day this snapshot became the one retrieval reads.
    ``coverage_start`` and ``coverage_end`` bound the dates its law is complete
    for. ``corpus_digest`` identifies the exact corpus file it was built from,
    and ``embedding_model`` the model (and revision) its index was embedded
    with: a question embedded by any other model cannot be compared with it.
    """

    version_id: UUID
    label: str
    status: KnowledgeBaseStatus
    coverage_start: date
    coverage_end: date
    corpus_digest: str
    embedding_model: str
    provision_count: int
    created_at: datetime
    effective_date: date | None = None
    published_at: datetime | None = None

    def covers(self, day: date) -> bool:
        """True when the corpus holds the law in force on ``day``."""
        return self.coverage_start <= day <= self.coverage_end

    def activated(self, now: datetime) -> KnowledgeBaseVersion:
        """Becomes the version retrieval reads, from today (in Pakistan)."""
        return replace(
            self,
            status=KnowledgeBaseStatus.ACTIVE,
            effective_date=pakistan_date(now),
            published_at=now,
        )

    def retired(self) -> KnowledgeBaseVersion:
        """Replaced by a newer version; its evidence rows stay valid."""
        return replace(self, status=KnowledgeBaseStatus.RETIRED)


def evidence_id_for(knowledge_base_version_id: UUID, version_id: str) -> UUID:
    """The stable id of one provision version as evidence from one knowledge-base version."""
    return uuid5(EVIDENCE_NAMESPACE, f"{knowledge_base_version_id}:{version_id}")


@dataclass(frozen=True, slots=True)
class RetrievedEvidence:
    """A provision returned for a question or calculation (SRS 3.2.4, RetrievedEvidence).

    ``score`` ranks the set; ``routes`` say how it was found and ``cited_by``
    which returned provisions led to it by cross-reference.
    """

    evidence_id: UUID
    knowledge_base_version_id: UUID
    provision: ProvisionVersion
    score: float
    routes: tuple[EvidenceRoute, ...]
    cited_by: tuple[str, ...] = ()

    @property
    def effective_date(self) -> date:
        """The date this version of the provision took effect."""
        return self.provision.effective_from

    def as_record(self) -> EvidenceRecord:
        """What is stored for later audit: the citation and the text it held."""
        provision = self.provision
        return EvidenceRecord(
            evidence_id=self.evidence_id,
            knowledge_base_version_id=self.knowledge_base_version_id,
            provision_version_id=provision.version_id,
            source_title=provision.source_title,
            section_ref=provision.section_ref,
            effective_date=provision.effective_from,
            source_url=provision.source_url,
            snippet=provision.text,
        )


@dataclass(frozen=True, slots=True)
class EvidenceRecord:
    """A ``retrieved_evidence`` row (brief section 7): enough to cite and to re-read."""

    evidence_id: UUID
    knowledge_base_version_id: UUID
    provision_version_id: str
    source_title: str
    section_ref: str
    effective_date: date
    source_url: str
    snippet: str
