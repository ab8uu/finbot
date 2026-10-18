"""Persistence contract for knowledge-base versions and retrieved evidence."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from finbot.domain.models.knowledge_base import EvidenceRecord, KnowledgeBaseVersion


class IKnowledgeBaseRepository(Protocol):
    """At most one version is ACTIVE; evidence rows are written once and never changed."""

    async def add_version(self, version: KnowledgeBaseVersion) -> None:
        """Record a new (draft) version."""
        ...

    async def save_version(self, version: KnowledgeBaseVersion) -> None:
        """Persist a status change; retire the old ACTIVE version before activating a new one."""
        ...

    async def get_version(self, version_id: UUID) -> KnowledgeBaseVersion | None:
        """One version by id."""
        ...

    async def active_version(self) -> KnowledgeBaseVersion | None:
        """The version retrieval reads, if one has been published."""
        ...

    async def latest_built_from(
        self, corpus_digest: str, embedding_model: str
    ) -> KnowledgeBaseVersion | None:
        """The most recently created version built from this corpus file with this model."""
        ...

    async def record_evidence(self, records: Sequence[EvidenceRecord]) -> None:
        """Store evidence rows; a row already stored under the same id is left as it is."""
        ...

    async def get_evidence(self, evidence_ids: Sequence[UUID]) -> Sequence[EvidenceRecord]:
        """Stored evidence rows, in the order asked; unknown ids are skipped."""
        ...
