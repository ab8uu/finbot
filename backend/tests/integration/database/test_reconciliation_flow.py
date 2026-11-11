"""UC-07 to UC-09 end to end against real PostgreSQL and a real blob volume.

The masker is the deterministic pattern masker and embeddings are a fake:
the real models have their own suite. Everything else - services, graph,
runners, repositories, constraints, encryption - is the production code.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from finbot.application.consent_service import ConsentService
from finbot.application.finding_service import FindingService, RecordCorrection
from finbot.application.reconciliation_consent_participants import (
    FindingConsentParticipant,
    TransactionConsentParticipant,
)
from finbot.application.reconciliation_service import ReconciliationService
from finbot.application.reconciliation_views import ReconciliationQueryService
from finbot.application.transaction_import_service import ImportUpload, TransactionImportService
from finbot.domain.enums import (
    DocumentStatus,
    DocumentType,
    FieldProtection,
    FindingType,
    ImportStatus,
    ResolutionStatus,
    RunStatus,
    UserRole,
)
from finbot.domain.exceptions import FieldValidationError
from finbot.domain.models.document import FinancialDocument
from finbot.domain.models.extracted_field import ExtractedField, PlainValue
from finbot.domain.models.reconciliation import Thresholds
from finbot.domain.models.user import User
from finbot.domain.salary_certificate import monthly_field
from finbot.infrastructure.clock import SystemClock
from finbot.infrastructure.crypto.envelope_cipher import AesGcmEnvelopeCipher
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork
from finbot.infrastructure.storage.filesystem_blob_store import FilesystemBlobStore
from finbot.orchestration.import_runner import ImportDependencies, ImportRunner
from finbot.orchestration.nodes.reconciliation.dependencies import ReconciliationDependencies
from finbot.orchestration.reconciliation_graph import build_reconciliation_graph
from finbot.orchestration.reconciliation_runner import ReconciliationRunner
from tests.fakes.document_fakes import RecordingJobQueue
from tests.fakes.ingestion import PatternMasker
from tests.fakes.reconciliation import DEMO_STATEMENT, SpyEmbeddings
from tests.unit.services.reconciliation.builders import DEMO

pytestmark = pytest.mark.integration


class Flow:
    """The M3 services and runners over one real database and blob directory."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession], blobs: Path) -> None:
        def unit_of_work() -> SqlAlchemyUnitOfWork:
            return SqlAlchemyUnitOfWork(session_factory)

        self.unit_of_work = unit_of_work
        self.cipher = AesGcmEnvelopeCipher(b"k" * 32)
        self.queue = RecordingJobQueue()
        store, clock = FilesystemBlobStore(blobs), SystemClock()
        self.imports = TransactionImportService(
            unit_of_work=unit_of_work,
            blob_store=store,
            cipher=self.cipher,
            job_queue=self.queue,
            clock=clock,
        )
        self.import_runner = ImportRunner(
            ImportDependencies(unit_of_work, store, self.cipher, clock)
        )
        self.runs = ReconciliationService(
            unit_of_work=unit_of_work, job_queue=self.queue, clock=clock
        )
        dependencies = ReconciliationDependencies(
            unit_of_work=unit_of_work,
            cipher=self.cipher,
            masker=PatternMasker(),
            embeddings=SpyEmbeddings(),
            clock=clock,
        )
        self.run_runner = ReconciliationRunner(
            dependencies, build_reconciliation_graph(dependencies)
        )
        self.queries = ReconciliationQueryService(unit_of_work=unit_of_work, cipher=self.cipher)
        self.findings = FindingService(unit_of_work=unit_of_work, cipher=self.cipher, clock=clock)
        self.consent = ConsentService(
            unit_of_work=unit_of_work,
            clock=clock,
            participants=[TransactionConsentParticipant(store), FindingConsentParticipant()],
        )

    async def user_with_certificate(
        self, document_type: DocumentType = DocumentType.SALARY_CERTIFICATE
    ) -> tuple[User, UUID]:
        clock = SystemClock()
        user = User(
            uuid4(),
            "Flow Test",
            f"flow.{uuid4().hex}@example.test",
            "h",
            UserRole.CITIZEN,
            clock.now(),
        ).with_consent(clock.now())
        certificate = json.loads((DEMO / "manifest.json").read_text(encoding="utf-8"))
        values = {
            "employer_name": certificate["salary_certificate"]["ground_truth"]["employer_name"]
        }
        for month in certificate["salary_certificate"]["monthly"]:
            values[monthly_field(month["month"], "net_paid")] = month["net"]
        document = FinancialDocument(
            uuid4(),
            user.user_id,
            document_type,
            2026,
            "application/pdf",
            DocumentStatus.EXTRACTED,
            clock.now(),
            "documents/x",
            b"\x01key",
        )
        fields = [
            ExtractedField(
                uuid4(),
                document.document_id,
                name,
                FieldProtection.PLAIN,
                PlainValue(value),
                0.99,
                is_confirmed=True,
            )
            for name, value in values.items()
        ]
        async with self.unit_of_work() as unit:
            await unit.users.add(user)
            await unit.documents.add(document)
            await unit.documents.replace_fields(document.document_id, fields)
            await unit.commit()
        return user, document.document_id

    async def completed_run(self) -> tuple[User, UUID]:
        user, document_id = await self.user_with_certificate()
        preview = await self.imports.upload(
            ImportUpload(user.user_id, "statement.csv", DEMO_STATEMENT)
        )
        await self.imports.confirm_mapping(
            user.user_id, preview.transaction_import.import_id, preview.proposal
        )
        await self.import_runner.run(self.queue.imports[-1])
        run = await self.runs.request_run(
            user.user_id, [document_id], [preview.transaction_import.import_id], Thresholds()
        )
        await self.run_runner.run(self.queue.runs[-1])
        return user, run.run_id


@pytest.fixture
def flow(session_factory: async_sessionmaker[AsyncSession], tmp_path: Path) -> Flow:
    return Flow(session_factory, tmp_path / "blobs")


async def test_the_demo_journey_produces_the_three_planted_findings(flow: Flow) -> None:
    user, run_id = await flow.completed_run()

    report = await flow.queries.report(user.user_id, run_id)

    assert (report.run.status, len(report.paired)) == (RunStatus.COMPLETED, 11)
    assert sorted(f.finding_type for f in report.findings) == sorted(
        [FindingType.MISSING, FindingType.INCONSISTENT_AMOUNT, FindingType.DUPLICATE]
    )


async def test_an_amount_correction_resolves_its_finding_in_the_database(flow: Flow) -> None:
    user, run_id = await flow.completed_run()
    report = await flow.queries.report(user.user_id, run_id)
    finding = next(f for f in report.findings if f.finding_type is FindingType.INCONSISTENT_AMOUNT)

    resolved = await flow.findings.resolve(
        user.user_id,
        finding.finding_id,
        RecordCorrection(finding.record_ids[0], amount=Decimal("261166.00")),
    )

    reread = await flow.queries.finding(user.user_id, finding.finding_id)
    assert (resolved.resolution_status, reread.finding.resolution_status) == (
        ResolutionStatus.RESOLVED,
        ResolutionStatus.RESOLVED,
    )


async def test_escalation_stores_its_case_summary(flow: Flow) -> None:
    user, run_id = await flow.completed_run()
    report = await flow.queries.report(user.user_id, run_id)
    finding = next(f for f in report.findings if f.finding_type is FindingType.MISSING)

    await flow.findings.escalate(user.user_id, finding.finding_id)

    reread = await flow.queries.finding(user.user_id, finding.finding_id)
    assert reread.finding.escalation_payload is not None
    assert reread.finding.escalation_payload["finding_type"] == "MISSING"


async def test_withdrawal_deletes_records_and_clears_findings_in_the_database(flow: Flow) -> None:
    user, run_id = await flow.completed_run()

    await flow.consent.withdraw(user.user_id, consequences_confirmed=True)

    async with flow.unit_of_work() as unit:
        (kept,) = await unit.transactions.list_imports_for_user(user.user_id)
        records = await unit.transactions.count_records(kept.import_id)
        findings = await unit.reconciliation.list_findings(run_id)
    assert (records, kept.status, kept.accepted_count, kept.wrapped_data_key) == (
        0,
        ImportStatus.IMPORTED,
        36,
        None,
    )
    assert {f.description for f in findings} == {None}


async def test_a_bank_statement_is_reconciled_through_its_records(flow: Flow) -> None:
    user, document_id = await flow.user_with_certificate(DocumentType.BANK_STATEMENT)
    preview = await flow.imports.upload(ImportUpload(user.user_id, "statement.csv", DEMO_STATEMENT))

    with pytest.raises(FieldValidationError) as refused:
        await flow.runs.request_run(
            user.user_id, [document_id], [preview.transaction_import.import_id], Thresholds()
        )

    assert "document_not_reconcilable" in str(refused.value)
