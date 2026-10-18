from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import uuid4

from finbot.domain.enums import KnowledgeBaseStatus
from finbot.domain.models.knowledge_base import (
    Amendment,
    KnowledgeBaseVersion,
    ProvisionVersion,
    evidence_id_for,
)

FINANCE_ACT_2026 = Amendment("FINANCE-ACT-2026", "Finance Act, 2026", date(2026, 7, 1))


def _version(**changes: object) -> ProvisionVersion:
    values: dict[str, object] = {
        "version_id": "ITO2001-SCH1-P1-DIV1-CL2-TY2026",
        "provision_id": "ITO2001-SCH1-P1-DIV1-CL2",
        "source_title": "Income Tax Ordinance, 2001 - First Schedule",
        "section_ref": "First Schedule, Part I, Division I, clause (2)",
        "heading": "Rates for salaried individuals",
        "effective_from": date(2025, 7, 1),
        "effective_to": date(2026, 6, 30),
        "source_url": "https://download1.fbr.gov.pk/Docs/example.pdf",
        "text": "(2) Where the income of an individual ...",
    }
    values.update(changes)
    return ProvisionVersion(**values)  # type: ignore[arg-type]


def test_a_version_is_in_force_on_both_ends_of_its_period_and_not_beyond() -> None:
    version = _version()

    assert version.in_force_on(date(2025, 7, 1))
    assert version.in_force_on(date(2026, 6, 30))
    assert not version.in_force_on(date(2025, 6, 30))
    assert not version.in_force_on(date(2026, 7, 1))


def test_an_open_ended_version_stays_in_force() -> None:
    assert _version(effective_to=None).in_force_on(date(2040, 1, 1))


def test_an_amended_version_notes_the_amendment_and_what_it_replaced() -> None:
    version = _version(
        version_id="ITO2001-SCH1-P1-DIV1-CL2-TY2027",
        effective_from=date(2026, 7, 1),
        effective_to=None,
        amended_by=FINANCE_ACT_2026,
        supersedes="ITO2001-SCH1-P1-DIV1-CL2-TY2026",
    )

    assert version.amendment_note == (
        "Text as amended by the Finance Act, 2026, in force from 2026-07-01;"
        " it replaces ITO2001-SCH1-P1-DIV1-CL2-TY2026."
    )
    assert _version().amendment_note is None


def test_a_knowledge_base_version_covers_only_its_dates() -> None:
    now = datetime(2026, 10, 17, 9, tzinfo=UTC)
    draft = KnowledgeBaseVersion(
        version_id=uuid4(),
        label="ITO 2001 salary subset",
        status=KnowledgeBaseStatus.DRAFT,
        coverage_start=date(2025, 7, 1),
        coverage_end=date(2027, 6, 30),
        corpus_digest="0" * 64,
        embedding_model="BAAI/bge-m3@5617a9f",
        provision_count=21,
        created_at=now,
    )

    assert draft.covers(date(2025, 7, 1))
    assert draft.covers(date(2027, 6, 30))
    assert not draft.covers(date(2025, 6, 30))
    assert not draft.covers(date(2027, 7, 1))

    active = draft.activated(now)
    assert (active.status, active.effective_date, active.published_at) == (
        KnowledgeBaseStatus.ACTIVE,
        date(2026, 10, 17),
        now,
    )
    assert active.retired().status is KnowledgeBaseStatus.RETIRED


def test_evidence_ids_are_stable_per_knowledge_base_and_provision_version() -> None:
    knowledge_base = uuid4()

    assert evidence_id_for(knowledge_base, "A") == evidence_id_for(knowledge_base, "A")
    assert evidence_id_for(knowledge_base, "A") != evidence_id_for(knowledge_base, "B")
    assert evidence_id_for(knowledge_base, "A") != evidence_id_for(uuid4(), "A")
