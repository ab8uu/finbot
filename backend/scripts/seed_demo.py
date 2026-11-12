"""Seed the demo account through the real pipeline (brief section 11, M6: demo data seeded).

The demo user is created already confirmed and consenting. Their documents
then go through exactly what a user's would: upload, OCR, masking and
extraction by the worker's own runners, and review. A value the scan leaves
flagged is corrected from the fixture's ground truth, as the demo user would
correct it on screen (UC-06). The bank export is imported with its proposed
mapping, and one reconciliation runs over everything, so the demo opens on
real findings rather than rows written by hand.

Every file is synthetic (``tests/fixtures``). The password comes from the
environment (``FINBOT_DEMO_PASSWORD``), never from code. Seeding an account
that already exists does nothing, so the job can run on every deploy.

Usage (from backend/, the root .env exported, stores up, migrations run):
    uv run python -m scripts.seed_demo
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import structlog
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from finbot.application.document_query_service import DocumentQueryService
from finbot.application.document_review_service import DocumentReviewService
from finbot.application.document_service import DocumentService, UploadCommand
from finbot.application.document_views import FieldPresenter
from finbot.application.reconciliation_service import ReconciliationService
from finbot.application.transaction_import_service import ImportUpload, TransactionImportService
from finbot.config import ENV_PREFIX, MAX_BCRYPT_ROUNDS, MIN_BCRYPT_ROUNDS, load_settings
from finbot.domain.enums import DocumentType, UserRole
from finbot.domain.models.reconciliation import Thresholds
from finbot.domain.models.user import User
from finbot.domain.password_policy import find_password_violations
from finbot.infrastructure.clock import SystemClock
from finbot.infrastructure.crypto.envelope_cipher import AesGcmEnvelopeCipher
from finbot.infrastructure.crypto.identifier_digest import HmacIdentifierProtector
from finbot.infrastructure.database.session import build_engine, build_session_factory
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork
from finbot.infrastructure.logging import configure_logging
from finbot.infrastructure.storage.filesystem_blob_store import FilesystemBlobStore
from finbot.jobs.worker import build_runners
from finbot.security.password_hasher import BcryptPasswordHasher
from finbot.services.document_intelligence.field_protection import FieldProtector

TAX_YEAR = 2026
FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
DEMO_DOCUMENTS = FIXTURES / "demo" / "documents"
KIND_DOCUMENTS = FIXTURES / "documents"
DOCUMENTS = (
    (DocumentType.SALARY_CERTIFICATE, DEMO_DOCUMENTS / "salary_certificate_en.pdf"),
    (DocumentType.WITHHOLDING_CERTIFICATE, KIND_DOCUMENTS / "withholding_certificate_en.pdf"),
    (DocumentType.INVOICE, KIND_DOCUMENTS / "invoice_en.pdf"),
)
STATEMENT = FIXTURES / "demo" / "transactions" / "bank_statement_ty2026.csv"

_logger = structlog.get_logger(__name__)


class DemoSettings(BaseSettings):
    """Who the demo user is; read only by this job."""

    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX, env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    demo_email: str = "demo@finbot.test"
    demo_password: SecretStr | None = None
    demo_full_name: str = "Areeb Nawaz Khokhar"
    password_hash_rounds: int = Field(default=12, ge=MIN_BCRYPT_ROUNDS, le=MAX_BCRYPT_ROUNDS)


class _RecordingQueue:
    """The seed runs each job itself, in order, instead of leaving it to the worker."""

    def __init__(self) -> None:
        self.jobs: list[UUID] = []

    async def enqueue_document_ingestion(self, job_id: UUID) -> None:
        self.jobs.append(job_id)

    async def enqueue_transaction_import(self, job_id: UUID) -> None:
        self.jobs.append(job_id)

    async def enqueue_reconciliation(self, job_id: UUID) -> None:
        self.jobs.append(job_id)

    async def enqueue_tax_question(self, job_id: UUID) -> None:
        self.jobs.append(job_id)

    async def enqueue_tax_calculation(self, job_id: UUID) -> None:
        self.jobs.append(job_id)


def ground_truth() -> dict[DocumentType, dict[str, str]]:
    """What each demo document truly says, field by field, for corrections at review."""
    manifest = json.loads((FIXTURES / "demo" / "manifest.json").read_text(encoding="utf-8"))
    certificate = manifest["salary_certificate"]
    salary = dict(certificate["ground_truth"])
    for month in certificate["monthly"]:
        for column, key in (
            ("gross_salary", "gross"),
            ("tax_deducted", "tax"),
            ("net_paid", "net"),
        ):
            salary[f"monthly.{month['month']}.{column}"] = month[key]
    truth = json.loads((FIXTURES / "documents" / "truth.json").read_text(encoding="utf-8"))
    return {
        DocumentType.SALARY_CERTIFICATE: salary,
        DocumentType.WITHHOLDING_CERTIFICATE: truth["withholding_certificate"],
        DocumentType.INVOICE: truth["invoice"],
    }


async def seed() -> str:
    """Create and fill the demo account; returns what was done."""
    settings, demo = load_settings(), DemoSettings()
    if demo.demo_password is None:
        raise SystemExit("set FINBOT_DEMO_PASSWORD (in the root .env) to seed the demo account")
    violations = find_password_violations(demo.demo_password.get_secret_value(), demo.demo_email)
    if violations:
        raise SystemExit(f"FINBOT_DEMO_PASSWORD breaks the password policy: {violations}")
    engine = build_engine(settings.database_url.get_secret_value())
    session_factory = build_session_factory(engine)

    def unit_of_work() -> SqlAlchemyUnitOfWork:
        return SqlAlchemyUnitOfWork(session_factory)

    async with unit_of_work() as unit:
        if await unit.users.get_by_email(demo.demo_email) is not None:
            await engine.dispose()
            return f"{demo.demo_email} already exists; nothing seeded"
    clock, queue = SystemClock(), _RecordingQueue()
    cipher = AesGcmEnvelopeCipher(settings.document_master_key_bytes)
    blobs = FilesystemBlobStore(settings.blob_storage_path)
    protector = FieldProtector(
        identifiers=HmacIdentifierProtector(
            settings.identifier_hmac_key.get_secret_value().encode()
        ),
        cipher=cipher,
    )
    shared: dict[str, Any] = {"unit_of_work": unit_of_work, "clock": clock}
    documents = DocumentService(blob_store=blobs, cipher=cipher, job_queue=queue, **shared)
    review = DocumentReviewService(cipher=cipher, field_protector=protector, **shared)
    queries = DocumentQueryService(
        blob_store=blobs,
        cipher=cipher,
        presenter=FieldPresenter(field_protector=protector, cipher=cipher),
        confidence_threshold=settings.extraction_confidence_threshold,
        unit_of_work=unit_of_work,
    )
    imports = TransactionImportService(blob_store=blobs, cipher=cipher, job_queue=queue, **shared)
    runs = ReconciliationService(job_queue=queue, **shared)
    runners, closers, _ = build_runners(settings)
    try:
        user = await _demo_user(unit_of_work, demo)
        truth = ground_truth()
        document_ids = []
        for document_type, path in DOCUMENTS:
            uploaded = await documents.upload(
                UploadCommand(user.user_id, document_type, TAX_YEAR, path.read_bytes())
            )
            await runners.ingestion.run(queue.jobs[-1])
            detail = await queries.get_detail(user.user_id, uploaded.document_id)
            corrections = {
                field.name: truth[document_type][field.name]
                for field in detail.fields
                if (field.flagged or field.issues) and field.name in truth[document_type]
            }
            await review.confirm(user.user_id, uploaded.document_id, corrections)
            document_ids.append(uploaded.document_id)
            _logger.info(
                "demo_document_confirmed", kind=document_type.value, corrected=len(corrections)
            )
        preview = await imports.upload(
            ImportUpload(user.user_id, STATEMENT.name, STATEMENT.read_bytes())
        )
        await imports.confirm_mapping(
            user.user_id, preview.transaction_import.import_id, preview.proposal
        )
        await runners.imports.run(queue.jobs[-1])
        run = await runs.request_run(
            user.user_id, document_ids, [preview.transaction_import.import_id], Thresholds()
        )
        await runners.reconciliation.run(queue.jobs[-1])
    finally:
        for close in closers:
            await close()
        await engine.dispose()
    return f"seeded {demo.demo_email}: {len(document_ids)} documents, 1 import, run {run.run_id}"


async def _demo_user(unit_of_work: Any, demo: DemoSettings) -> User:  # noqa: ANN401
    password = demo.demo_password.get_secret_value() if demo.demo_password else ""
    now = datetime.now(UTC)
    user = User(
        uuid4(),
        demo.demo_full_name,
        demo.demo_email,
        BcryptPasswordHasher(rounds=demo.password_hash_rounds).hash(password),
        UserRole.CITIZEN,
        now,
        email_verified_at=now,
    ).with_consent(now)
    async with unit_of_work() as unit:
        await unit.users.add(user)
        await unit.commit()
    return user


def main() -> None:
    """Seed once and report."""
    configure_logging(level="INFO", renders_json=False)
    sys.stdout.write(asyncio.run(seed()) + "\n")


if __name__ == "__main__":
    main()
