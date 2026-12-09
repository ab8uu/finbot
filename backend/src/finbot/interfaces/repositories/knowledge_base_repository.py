from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from finbot.domain.models.knowledge_base import EvidenceRecord, KnowledgeBaseVersion


class IKnowledgeBaseRepository(Protocol):
    async def add_version(self, version: KnowledgeBaseVersion) -> None: ...

    async def save_version(self, version: KnowledgeBaseVersion) -> None: ...

    async def get_version(self, version_id: UUID) -> KnowledgeBaseVersion | None: ...

    async def active_version(self) -> KnowledgeBaseVersion | None: ...

    async def latest_built_from(
        self, corpus_digest: str, embedding_model: str
    ) -> KnowledgeBaseVersion | None: ...

    async def record_evidence(self, records: Sequence[EvidenceRecord]) -> None: ...

    async def get_evidence(self, evidence_ids: Sequence[UUID]) -> Sequence[EvidenceRecord]: ...
