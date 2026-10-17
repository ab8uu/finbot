"""IKnowledgeBaseRepository over PostgreSQL."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from finbot.domain.enums import KnowledgeBaseStatus
from finbot.domain.models.knowledge_base import EvidenceRecord, KnowledgeBaseVersion
from finbot.infrastructure.database.tables import knowledge_base as tables


class SqlKnowledgeBaseRepository:
    """Knowledge-base versions and retrieved evidence."""

    def __init__(self, session: AsyncSession) -> None:
        """Operates inside the unit of work's session and transaction."""
        self._session = session

    async def add_version(self, version: KnowledgeBaseVersion) -> None:
        """Record a new version."""
        row = tables.KnowledgeBaseVersion(version_id=version.version_id)
        _copy(version, row)
        self._session.add(row)
        await self._session.flush()

    async def save_version(self, version: KnowledgeBaseVersion) -> None:
        """Persist a status change, flushed at once so the one-active index sees it in order."""
        row = await self._session.get(tables.KnowledgeBaseVersion, version.version_id)
        if row is None:
            raise LookupError("knowledge-base version to save does not exist")
        _copy(version, row)
        await self._session.flush()

    async def get_version(self, version_id: UUID) -> KnowledgeBaseVersion | None:
        """One version by id."""
        row = await self._session.get(tables.KnowledgeBaseVersion, version_id)
        return _to_version(row) if row is not None else None

    async def active_version(self) -> KnowledgeBaseVersion | None:
        """The ACTIVE version, if any."""
        statement = select(tables.KnowledgeBaseVersion).where(
            tables.KnowledgeBaseVersion.status == KnowledgeBaseStatus.ACTIVE
        )
        row = (await self._session.execute(statement)).scalar_one_or_none()
        return _to_version(row) if row is not None else None

    async def latest_built_from(
        self, corpus_digest: str, embedding_model: str
    ) -> KnowledgeBaseVersion | None:
        """Newest version built from this corpus file with this embedding model."""
        statement = (
            select(tables.KnowledgeBaseVersion)
            .where(
                tables.KnowledgeBaseVersion.corpus_digest == corpus_digest,
                tables.KnowledgeBaseVersion.embedding_model == embedding_model,
            )
            .order_by(tables.KnowledgeBaseVersion.created_at.desc())
            .limit(1)
        )
        row = (await self._session.execute(statement)).scalar_one_or_none()
        return _to_version(row) if row is not None else None

    async def record_evidence(self, records: Sequence[EvidenceRecord]) -> None:
        """Insert rows not yet stored; an evidence id names one immutable row."""
        if not records:
            return
        statement = (
            insert(tables.RetrievedEvidence)
            .values(
                [
                    {
                        "evidence_id": record.evidence_id,
                        "knowledge_base_version_id": record.knowledge_base_version_id,
                        "provision_version_id": record.provision_version_id,
                        "source_title": record.source_title,
                        "section_ref": record.section_ref,
                        "effective_date": record.effective_date,
                        "source_url": record.source_url,
                        "snippet": record.snippet,
                    }
                    for record in records
                ]
            )
            .on_conflict_do_nothing(index_elements=["evidence_id"])
        )
        await self._session.execute(statement)

    async def get_evidence(self, evidence_ids: Sequence[UUID]) -> Sequence[EvidenceRecord]:
        """Rows in the order asked."""
        if not evidence_ids:
            return []
        statement = select(tables.RetrievedEvidence).where(
            tables.RetrievedEvidence.evidence_id.in_(evidence_ids)
        )
        rows = {row.evidence_id: row for row in (await self._session.execute(statement)).scalars()}
        return [_to_record(rows[i]) for i in evidence_ids if i in rows]


def _copy(version: KnowledgeBaseVersion, row: tables.KnowledgeBaseVersion) -> None:
    row.label = version.label
    row.status = version.status
    row.coverage_start = version.coverage_start
    row.coverage_end = version.coverage_end
    row.corpus_digest = version.corpus_digest
    row.embedding_model = version.embedding_model
    row.provision_count = version.provision_count
    row.effective_date = version.effective_date
    row.published_at = version.published_at
    row.created_at = version.created_at


def _to_version(row: tables.KnowledgeBaseVersion) -> KnowledgeBaseVersion:
    return KnowledgeBaseVersion(
        version_id=row.version_id,
        label=row.label,
        status=row.status,
        coverage_start=row.coverage_start,
        coverage_end=row.coverage_end,
        corpus_digest=row.corpus_digest,
        embedding_model=row.embedding_model,
        provision_count=row.provision_count,
        created_at=row.created_at,
        effective_date=row.effective_date,
        published_at=row.published_at,
    )


def _to_record(row: tables.RetrievedEvidence) -> EvidenceRecord:
    return EvidenceRecord(
        evidence_id=row.evidence_id,
        knowledge_base_version_id=row.knowledge_base_version_id,
        provision_version_id=row.provision_version_id,
        source_title=row.source_title,
        section_ref=row.section_ref,
        effective_date=row.effective_date,
        source_url=row.source_url,
        snippet=row.snippet,
    )
