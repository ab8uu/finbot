"""The real M3 services, runners and graph over the in-memory stores.

The masker is the deterministic pattern masker and the embedding service a
small fake, so a whole import and reconciliation runs in milliseconds while
every real node, service and repository contract is exercised.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from uuid import UUID, uuid4

from finbot.application.consent_service import ConsentService
from finbot.application.document_consent_participant import DocumentConsentParticipant
from finbot.application.finding_service import FindingService
from finbot.application.reconciliation_consent_participants import (
    FindingConsentParticipant,
    TransactionConsentParticipant,
)
from finbot.application.reconciliation_service import ReconciliationService
from finbot.application.reconciliation_views import ReconciliationQueryService
from finbot.application.transaction_import_service import ImportUpload, TransactionImportService
from finbot.domain.enums import DocumentStatus, DocumentType, FieldProtection
from finbot.domain.models.document import FinancialDocument
from finbot.domain.models.extracted_field import ExtractedField, PlainValue
from finbot.domain.models.reconciliation import ReconciliationRun, Thresholds
from finbot.domain.models.transaction import TransactionImport
from finbot.domain.models.user import User
from finbot.domain.salary_certificate import monthly_field
from finbot.interfaces.embedding_service import EmbeddingUnavailableError, Vector
from finbot.interfaces.pii_masker import IPiiMasker
from finbot.orchestration.import_runner import ImportDependencies, ImportRunner
from finbot.orchestration.nodes.reconciliation.dependencies import ReconciliationDependencies
from finbot.orchestration.reconciliation_graph import build_reconciliation_graph
from finbot.orchestration.reconciliation_runner import ReconciliationRunner
from tests.fakes.harness import Harness
from tests.fakes.ingestion import PatternMasker
from tests.unit.services.reconciliation.builders import DEMO

DEMO_STATEMENT = (DEMO / "transactions" / "bank_statement_ty2026.csv").read_bytes()


@dataclass
class SpyEmbeddings:
    """Records every text it is asked to embed; can be made unavailable (E2.6)."""

    unavailable: bool = False
    texts: list[str] = field(default_factory=list)

    async def embed(self, texts: list[str]) -> list[Vector]:
        if self.unavailable:
            raise EmbeddingUnavailableError("model not loaded")
        self.texts.extend(texts)
        return [(1.0, 0.0) if "salary" in text.casefold() else (0.0, 1.0) for text in texts]


class ReconciliationHarness:
    """M3 on top of the shared harness: same store, clock, cipher and queue."""

    def __init__(self, harness: Harness, masker: IPiiMasker | None = None) -> None:
        self.harness = harness
        self.embeddings = SpyEmbeddings()
        unit_of_work, clock, cipher = harness.unit_of_work, harness.clock, harness.cipher
        self.imports = TransactionImportService(
            unit_of_work=unit_of_work,
            blob_store=harness.blobs,
            cipher=cipher,
            job_queue=harness.job_queue,
            clock=clock,
        )
        self.import_runner = ImportRunner(
            ImportDependencies(unit_of_work, harness.blobs, cipher, clock)
        )
        self.runs = ReconciliationService(
            unit_of_work=unit_of_work, job_queue=harness.job_queue, clock=clock
        )
        dependencies = ReconciliationDependencies(
            unit_of_work=unit_of_work,
            cipher=cipher,
            masker=masker or PatternMasker(),
            embeddings=self.embeddings,
            clock=clock,
        )
        self.run_runner = ReconciliationRunner(
            dependencies, build_reconciliation_graph(dependencies)
        )
        self.queries = ReconciliationQueryService(unit_of_work=unit_of_work, cipher=cipher)
        self.findings = FindingService(unit_of_work=unit_of_work, cipher=cipher, clock=clock)
        self.consent = ConsentService(
            unit_of_work=unit_of_work,
            clock=clock,
            participants=[
                DocumentConsentParticipant(harness.blobs),
                TransactionConsentParticipant(harness.blobs),
                FindingConsentParticipant(),
            ],
        )

    async def user(self, email: str = "areeb@example.test") -> User:
        return await self.harness.register_with_consent(email)

    async def confirmed_certificate(self, user: User, *, total_tax: str | None = None) -> UUID:
        """A demo certificate already confirmed (state Extracted), as UC-06 leaves it."""
        manifest = json.loads((DEMO / "manifest.json").read_text(encoding="utf-8"))
        certificate = manifest["salary_certificate"]
        values = {"employer_name": certificate["ground_truth"]["employer_name"]}
        values["total_tax_deducted"] = (
            total_tax or certificate["ground_truth"]["total_tax_deducted"]
        )
        for month in certificate["monthly"]:
            values[monthly_field(month["month"], "net_paid")] = month["net"]
            values[monthly_field(month["month"], "tax_deducted")] = month["tax"]
        document_id = uuid4()
        state = self.harness.store.state
        state.documents[document_id] = FinancialDocument(
            document_id=document_id,
            user_id=user.user_id,
            document_type=DocumentType.SALARY_CERTIFICATE,
            tax_year=2026,
            mime_type="application/pdf",
            status=DocumentStatus.EXTRACTED,
            uploaded_at=self.harness.clock.now(),
            storage_ref=f"documents/{document_id}",
            wrapped_data_key=self.harness.cipher.new_data_key().wrapped,
        )
        state.fields[document_id] = [
            ExtractedField(
                uuid4(),
                document_id,
                name,
                FieldProtection.PLAIN,
                PlainValue(value),
                0.99,
                is_confirmed=True,
            )
            for name, value in values.items()
        ]
        return document_id

    async def confirmed_statement(
        self,
        user: User,
        values: dict[str, str],
        *,
        status: DocumentStatus = DocumentStatus.EXTRACTED,
    ) -> UUID:
        """A scanned bank statement as UC-06 leaves it, its rows already confirmed."""
        return await self.confirmed_document(
            user, DocumentType.BANK_STATEMENT, values, status=status
        )

    async def confirmed_document(
        self,
        user: User,
        document_type: DocumentType,
        values: dict[str, str],
        *,
        status: DocumentStatus = DocumentStatus.EXTRACTED,
    ) -> UUID:
        """A document of any kind as UC-06 leaves it, its values already confirmed."""
        document_id = uuid4()
        state = self.harness.store.state
        state.documents[document_id] = FinancialDocument(
            document_id=document_id,
            user_id=user.user_id,
            document_type=document_type,
            tax_year=2026,
            mime_type="application/pdf",
            status=status,
            uploaded_at=self.harness.clock.now(),
            storage_ref=f"documents/{document_id}",
            wrapped_data_key=self.harness.cipher.new_data_key().wrapped,
        )
        state.fields[document_id] = [
            ExtractedField(
                uuid4(),
                document_id,
                name,
                FieldProtection.PLAIN,
                PlainValue(value),
                0.99,
                is_confirmed=True,
            )
            for name, value in values.items()
        ]
        return document_id

    async def imported(self, user: User, file: bytes = DEMO_STATEMENT) -> TransactionImport:
        """Upload, accept the proposed mapping, and let the worker store the rows."""
        preview = await self.imports.upload(ImportUpload(user.user_id, "statement.csv", file))
        await self.imports.confirm_mapping(
            user.user_id, preview.transaction_import.import_id, preview.proposal
        )
        await self.import_runner.run(self.harness.job_queue.imports[-1])
        return self.harness.store.state.reconciliation.imports[preview.transaction_import.import_id]

    async def reconciled(
        self,
        user: User,
        documents: list[UUID],
        imports: list[UUID],
        thresholds: Thresholds | None = None,
    ) -> ReconciliationRun:
        """Request a run and let the worker complete it."""
        run = await self.runs.request_run(
            user.user_id, documents, imports, thresholds or Thresholds()
        )
        await self.run_runner.run(self.harness.job_queue.runs[-1])
        return self.harness.store.state.reconciliation.runs[run.run_id]

    async def demo_run(self) -> tuple[User, ReconciliationRun]:
        """The demo journey up to a completed reconciliation."""
        user = await self.user()
        document_id = await self.confirmed_certificate(user)
        transaction_import = await self.imported(user)
        return user, await self.reconciled(user, [document_id], [transaction_import.import_id])
