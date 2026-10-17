"""Knowledge-base versions and retrieved evidence against real PostgreSQL."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from finbot.domain.enums import KnowledgeBaseStatus
from finbot.domain.models.knowledge_base import (
    EvidenceRecord,
    KnowledgeBaseVersion,
    evidence_id_for,
)
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork

pytestmark = pytest.mark.integration

NOW = datetime(2026, 10, 17, 9, 0, tzinfo=UTC)
SessionFactory = async_sessionmaker[AsyncSession]


def _draft(digest: str | None = None) -> KnowledgeBaseVersion:
    return KnowledgeBaseVersion(
        version_id=uuid4(),
        label="ITO 2001 salary subset",
        status=KnowledgeBaseStatus.DRAFT,
        coverage_start=date(2025, 7, 1),
        coverage_end=date(2027, 6, 30),
        corpus_digest=digest or uuid4().hex * 2,
        embedding_model="BAAI/bge-m3@test",
        provision_count=19,
        created_at=NOW,
    )


def _record(version: KnowledgeBaseVersion, provision_version_id: str) -> EvidenceRecord:
    return EvidenceRecord(
        evidence_id=evidence_id_for(version.version_id, provision_version_id),
        knowledge_base_version_id=version.version_id,
        provision_version_id=provision_version_id,
        source_title="Income Tax Ordinance, 2001",
        section_ref="Section 149(1)",
        effective_date=date(2025, 7, 1),
        source_url="https://download1.fbr.gov.pk/Docs/example.pdf",
        snippet="149. Salary.— (1) Every person responsible for paying salary ...",
    )


async def _activate(session_factory: SessionFactory, version: KnowledgeBaseVersion) -> None:
    """Retire whatever is active, then activate ``version``: the order the index needs."""
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        current = await unit.knowledge_base.active_version()
        if current is not None:
            await unit.knowledge_base.save_version(current.retired())
        await unit.knowledge_base.save_version(version.activated(NOW))
        await unit.commit()


async def test_a_version_moves_from_draft_to_active_to_retired(
    session_factory: SessionFactory,
) -> None:
    first, second = _draft(), _draft()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.knowledge_base.add_version(first)
        await unit.knowledge_base.add_version(second)
        await unit.commit()

    await _activate(session_factory, first)
    await _activate(session_factory, second)

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        active = await unit.knowledge_base.active_version()
        retired = await unit.knowledge_base.get_version(first.version_id)
    assert active is not None
    assert active.version_id == second.version_id
    assert active.effective_date == date(2026, 10, 17)
    assert retired is not None
    assert retired.status is KnowledgeBaseStatus.RETIRED


async def test_the_database_allows_only_one_active_version(
    session_factory: SessionFactory,
) -> None:
    first, second = _draft(), _draft()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.knowledge_base.add_version(first)
        await unit.knowledge_base.add_version(second)
        await unit.commit()
    await _activate(session_factory, first)

    with pytest.raises(IntegrityError, match="one_active"):
        async with SqlAlchemyUnitOfWork(session_factory) as unit:
            await unit.knowledge_base.save_version(second.activated(NOW))


async def test_a_draft_cannot_claim_a_publication_time(session_factory: SessionFactory) -> None:
    with pytest.raises(IntegrityError, match="published_unless_draft"):
        async with SqlAlchemyUnitOfWork(session_factory) as unit:
            await unit.knowledge_base.add_version(replace(_draft(), published_at=NOW))


async def test_the_latest_version_with_a_digest_is_found(session_factory: SessionFactory) -> None:
    digest = uuid4().hex * 2
    older = _draft(digest)
    newer = replace(_draft(digest), created_at=datetime(2026, 10, 18, tzinfo=UTC))
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.knowledge_base.add_version(older)
        await unit.knowledge_base.add_version(newer)
        await unit.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        found = await unit.knowledge_base.latest_built_from(digest, "BAAI/bge-m3@test")
        missing = await unit.knowledge_base.latest_built_from("f" * 64, "BAAI/bge-m3@test")
        other_model = await unit.knowledge_base.latest_built_from(digest, "another/model@1")

    assert found is not None
    assert found.version_id == newer.version_id
    assert missing is None
    assert other_model is None


async def test_evidence_is_stored_once_and_read_back_in_order(
    session_factory: SessionFactory,
) -> None:
    version = _draft()
    first, second = _record(version, "ITO2001-S149-1"), _record(version, "ITO2001-S12")
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.knowledge_base.add_version(version)
        await unit.knowledge_base.record_evidence([first, second])
        await unit.knowledge_base.record_evidence([first])
        await unit.knowledge_base.record_evidence([])
        await unit.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        stored = await unit.knowledge_base.get_evidence(
            [second.evidence_id, uuid4(), first.evidence_id]
        )
        none = await unit.knowledge_base.get_evidence([])

    assert stored == [second, first]
    assert none == []


async def test_evidence_keeps_its_knowledge_base_version_alive(
    session_factory: SessionFactory,
) -> None:
    version = _draft()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.knowledge_base.add_version(version)
        await unit.knowledge_base.record_evidence([_record(version, "ITO2001-S12")])
        await unit.commit()

    with pytest.raises(IntegrityError, match="fk_retrieved_evidence_knowledge_base_version"):
        async with SqlAlchemyUnitOfWork(session_factory) as unit:
            await unit._require_session().execute(
                text("DELETE FROM knowledge_base_versions WHERE version_id = :id"),
                {"id": version.version_id},
            )


async def test_saving_an_unknown_version_fails(session_factory: SessionFactory) -> None:
    with pytest.raises(LookupError):
        async with SqlAlchemyUnitOfWork(session_factory) as unit:
            await unit.knowledge_base.save_version(_draft())
