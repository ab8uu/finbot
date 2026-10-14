"""Reconciliation runs, matches and findings against real PostgreSQL."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from finbot.domain.enums import (
    DocumentStatus,
    DocumentType,
    FindingType,
    ImportFileFormat,
    ImportStatus,
    MatchClass,
    MatchMethod,
    RunStatus,
    Severity,
    UserRole,
)
from finbot.domain.models.document import FinancialDocument
from finbot.domain.models.reconciliation import (
    DiscrepancyFinding,
    FieldComparison,
    MatchResult,
    ReconciliationRun,
    Thresholds,
)
from finbot.domain.models.transaction import TransactionImport, header_signature
from finbot.domain.models.user import User
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork

pytestmark = pytest.mark.integration

NOW = datetime(2026, 10, 14, 9, 0, tzinfo=UTC)
SessionFactory = async_sessionmaker[AsyncSession]


async def _stored_run(session_factory: SessionFactory) -> ReconciliationRun:
    """A user with one document and one import, and a queued run over both."""
    user_id = uuid4()
    document = FinancialDocument(
        document_id=uuid4(),
        user_id=user_id,
        document_type=DocumentType.SALARY_CERTIFICATE,
        tax_year=2026,
        mime_type="application/pdf",
        status=DocumentStatus.EXTRACTED,
        uploaded_at=NOW,
        storage_ref="documents/x",
        wrapped_data_key=b"\x01key",
    )
    transaction_import = TransactionImport(
        import_id=uuid4(),
        user_id=user_id,
        source_filename="statement.csv",
        file_format=ImportFileFormat.CSV,
        status=ImportStatus.AWAITING_MAPPING,
        headers=("Date",),
        header_signature=header_signature(("Date",)),
        total_rows=1,
        uploaded_at=NOW,
        storage_ref="imports/x/uploaded-file",
        wrapped_data_key=b"\x01key",
    )
    run = ReconciliationRun(
        run_id=uuid4(),
        user_id=user_id,
        status=RunStatus.QUEUED,
        thresholds=Thresholds(match_threshold=0.9, probable_threshold=0.5, amount_tolerance=0.05),
        document_ids=(document.document_id,),
        import_ids=(transaction_import.import_id,),
        requested_at=NOW,
    )
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.users.add(
            User(
                user_id, "Run Test", f"runs.{uuid4().hex}@example.test", "h", UserRole.CITIZEN, NOW
            )
        )
        await unit.documents.add(document)
        await unit.transactions.add_import(transaction_import)
        await unit.reconciliation.add_run(run)
        await unit.commit()
    return run


def _finding(run_id: UUID, severity: Severity, confidence: float = 0.9) -> DiscrepancyFinding:
    return DiscrepancyFinding(
        finding_id=uuid4(),
        run_id=run_id,
        finding_type=FindingType.INCONSISTENT_AMOUNT,
        severity=severity,
        confidence=confidence,
        description="The credit is Rs 10,000.00 less than the certified net pay.",
        comparison=(FieldComparison("amount", "261166.00", "251166.00", differs=True),),
        left_ref="doc:2026-03",
        record_ids=(uuid4(),),
        match_method=MatchMethod.FUZZY,
        match_score=0.91,
    )


def _match(run_id: UUID, method: MatchMethod) -> MatchResult:
    return MatchResult(
        match_id=uuid4(),
        run_id=run_id,
        left_ref="doc:2025-07",
        right_ref=str(uuid4()),
        method=method,
        match_class=MatchClass.MATCHED,
        score=0.97,
        reasons={"name_similarity": 0.93, "amount_difference": "0.00"},
        selected=method is MatchMethod.FUZZY,
    )


async def test_a_run_round_trips_with_what_it_covers(session_factory: SessionFactory) -> None:
    run = await _stored_run(session_factory)

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        loaded = await unit.reconciliation.get_run(run.run_id)

    assert loaded == run


async def test_a_completed_run_keeps_its_counts(session_factory: SessionFactory) -> None:
    run = await _stored_run(session_factory)
    completed = run.started(NOW).completed(
        NOW,
        record_count=36,
        entry_count=12,
        matched_count=10,
        finding_count=3,
        semantic_available=False,
    )

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.reconciliation.save_run(completed)
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        loaded = await unit.reconciliation.get_run(run.run_id)

    assert loaded == completed


async def test_results_replace_an_earlier_attempts(session_factory: SessionFactory) -> None:
    run = await _stored_run(session_factory)
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.reconciliation.replace_results(
            run.run_id,
            [_match(run.run_id, MatchMethod.EXACT)],
            [_finding(run.run_id, Severity.LOW)],
        )
        await unit.commit()

    retry_matches = [_match(run.run_id, MatchMethod.FUZZY)]
    retry_findings = [_finding(run.run_id, Severity.HIGH)]
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.reconciliation.replace_results(run.run_id, retry_matches, retry_findings)
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        stored = (
            await unit.reconciliation.list_matches(run.run_id),
            await unit.reconciliation.list_findings(run.run_id),
        )

    assert stored == (retry_matches, retry_findings)


async def test_findings_are_listed_most_severe_first(session_factory: SessionFactory) -> None:
    run = await _stored_run(session_factory)
    low = _finding(run.run_id, Severity.LOW)
    high = _finding(run.run_id, Severity.HIGH, confidence=0.7)
    surer_high = _finding(run.run_id, Severity.HIGH, confidence=0.95)

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.reconciliation.replace_results(run.run_id, [], [low, high, surer_high])
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        listed = await unit.reconciliation.list_findings(run.run_id)

    assert [f.finding_id for f in listed] == [
        surer_high.finding_id,
        high.finding_id,
        low.finding_id,
    ]


async def test_an_escalated_finding_keeps_its_case_summary(
    session_factory: SessionFactory,
) -> None:
    run = await _stored_run(session_factory)
    finding = _finding(run.run_id, Severity.MEDIUM)
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.reconciliation.replace_results(run.run_id, [], [finding])
        await unit.commit()

    escalated = finding.escalated({"finding_type": "INCONSISTENT_AMOUNT"}, NOW)
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.reconciliation.save_finding(escalated)
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        loaded = await unit.reconciliation.get_finding(finding.finding_id)

    assert loaded == escalated


async def test_withdrawal_clears_explanations_but_keeps_the_findings(
    session_factory: SessionFactory,
) -> None:
    run = await _stored_run(session_factory)
    finding = _finding(run.run_id, Severity.MEDIUM).accepted("Arrears paid in April.", NOW)
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.reconciliation.replace_results(run.run_id, [], [finding])
        await unit.commit()

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        cleared = await unit.reconciliation.clear_content_for_user(run.user_id)
        await unit.commit()
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        loaded = await unit.reconciliation.get_finding(finding.finding_id)

    assert cleared == 1
    assert loaded == finding.content_cleared()


async def test_unfinished_runs_are_listed_for_cancellation(
    session_factory: SessionFactory,
) -> None:
    run = await _stored_run(session_factory)

    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        unfinished = await unit.reconciliation.list_unfinished_runs_for_user(run.user_id)

    assert [r.run_id for r in unfinished] == [run.run_id]


async def test_a_failed_run_must_say_why(
    engine: AsyncEngine, session_factory: SessionFactory
) -> None:
    run = await _stored_run(session_factory)

    with pytest.raises(IntegrityError, match="failed_has_reason"):
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    "UPDATE reconciliation_runs SET status = 'FAILED', completed_at = now()"
                    " WHERE run_id = :id"
                ),
                {"id": run.run_id},
            )


async def test_an_accepted_finding_must_record_the_reason(
    engine: AsyncEngine, session_factory: SessionFactory
) -> None:
    run = await _stored_run(session_factory)
    finding = _finding(run.run_id, Severity.MEDIUM)
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        await unit.reconciliation.replace_results(run.run_id, [], [finding])
        await unit.commit()

    with pytest.raises(IntegrityError, match="accepted_has_reason"):
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    "UPDATE discrepancy_findings SET resolution_status = 'ACCEPTED',"
                    " decided_at = now() WHERE finding_id = :id"
                ),
                {"id": finding.finding_id},
            )
