from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, datetime
from uuid import UUID, uuid5

from finbot.domain.enums import EvidenceRoute, KnowledgeBaseStatus
from finbot.domain.tax_year import pakistan_date

EVIDENCE_NAMESPACE = UUID("6f1d3c52-8a0e-4c8b-9a51-3b7e2f0d9c41")


@dataclass(frozen=True, slots=True)
class Amendment:
    amendment_id: str
    title: str
    effective_date: date


@dataclass(frozen=True, slots=True)
class Topic:
    topic_id: str
    label: str
    description: str
    aliases: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ProvisionVersion:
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
        ends_after = self.effective_to is None or day <= self.effective_to
        return self.effective_from <= day and ends_after

    @property
    def amendment_note(self) -> str | None:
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
    provision_id: str
    heading: str
    topics: tuple[str, ...]
    cites: tuple[str, ...]
    versions: tuple[ProvisionVersion, ...]

    def version_on(self, day: date) -> ProvisionVersion | None:
        return next((version for version in self.versions if version.in_force_on(day)), None)


@dataclass(frozen=True, slots=True)
class KnowledgeBaseVersion:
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
        return self.coverage_start <= day <= self.coverage_end

    def activated(self, now: datetime) -> KnowledgeBaseVersion:
        return replace(
            self,
            status=KnowledgeBaseStatus.ACTIVE,
            effective_date=pakistan_date(now),
            published_at=now,
        )

    def retired(self) -> KnowledgeBaseVersion:
        return replace(self, status=KnowledgeBaseStatus.RETIRED)


def evidence_id_for(knowledge_base_version_id: UUID, version_id: str) -> UUID:
    return uuid5(EVIDENCE_NAMESPACE, f"{knowledge_base_version_id}:{version_id}")


@dataclass(frozen=True, slots=True)
class RetrievedEvidence:
    evidence_id: UUID
    knowledge_base_version_id: UUID
    provision: ProvisionVersion
    score: float
    routes: tuple[EvidenceRoute, ...]
    cited_by: tuple[str, ...] = ()

    @property
    def effective_date(self) -> date:
        return self.provision.effective_from

    def as_record(self) -> EvidenceRecord:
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
    evidence_id: UUID
    knowledge_base_version_id: UUID
    provision_version_id: str
    source_title: str
    section_ref: str
    effective_date: date
    source_url: str
    snippet: str
