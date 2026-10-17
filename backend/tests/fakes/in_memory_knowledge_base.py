"""In-memory IKnowledgeBaseRepository, with the one-active rule the database enforces."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from uuid import UUID

from finbot.domain.enums import KnowledgeBaseStatus
from finbot.domain.models.knowledge_base import EvidenceRecord, KnowledgeBaseVersion


@dataclass
class KnowledgeBaseState:
    versions: dict[UUID, KnowledgeBaseVersion] = field(default_factory=dict)
    evidence: dict[UUID, EvidenceRecord] = field(default_factory=dict)

    def copy(self) -> KnowledgeBaseState:
        return KnowledgeBaseState(dict(self.versions), dict(self.evidence))


class InMemoryKnowledgeBaseRepository:
    def __init__(self, state: KnowledgeBaseState) -> None:
        self._state = state

    async def add_version(self, version: KnowledgeBaseVersion) -> None:
        self._check_one_active(version)
        self._state.versions[version.version_id] = version

    async def save_version(self, version: KnowledgeBaseVersion) -> None:
        if version.version_id not in self._state.versions:
            raise LookupError("knowledge-base version to save does not exist")
        self._check_one_active(version)
        self._state.versions[version.version_id] = version

    async def get_version(self, version_id: UUID) -> KnowledgeBaseVersion | None:
        return self._state.versions.get(version_id)

    async def active_version(self) -> KnowledgeBaseVersion | None:
        return next(
            (v for v in self._state.versions.values() if v.status is KnowledgeBaseStatus.ACTIVE),
            None,
        )

    async def latest_built_from(
        self, corpus_digest: str, embedding_model: str
    ) -> KnowledgeBaseVersion | None:
        matching = [
            v
            for v in self._state.versions.values()
            if (v.corpus_digest, v.embedding_model) == (corpus_digest, embedding_model)
        ]
        return max(matching, key=lambda v: v.created_at, default=None)

    async def record_evidence(self, records: Sequence[EvidenceRecord]) -> None:
        for record in records:
            self._state.evidence.setdefault(record.evidence_id, record)

    async def get_evidence(self, evidence_ids: Sequence[UUID]) -> Sequence[EvidenceRecord]:
        return [self._state.evidence[i] for i in evidence_ids if i in self._state.evidence]

    def _check_one_active(self, version: KnowledgeBaseVersion) -> None:
        if version.status is not KnowledgeBaseStatus.ACTIVE:
            return
        others = [
            v
            for v in self._state.versions.values()
            if v.status is KnowledgeBaseStatus.ACTIVE and v.version_id != version.version_id
        ]
        if others:
            raise AssertionError("a second ACTIVE knowledge-base version (unique index)")
