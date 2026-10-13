"""The real ingestion pipeline over in-memory stores, with scripted models.

OCR returns recorded PaddleOCR output and masking uses the deterministic
patterns, so tests exercise every real node and service quickly. Both can be
told to fail a number of times, to exercise the retry rules.
"""

from __future__ import annotations

from uuid import UUID

from finbot.application.document_service import UploadCommand
from finbot.domain.enums import AuditAction, DocumentType
from finbot.domain.models.document import FinancialDocument
from finbot.interfaces.ocr_engine import OcrEngineError, OcrResult
from finbot.interfaces.pii_masker import MaskedText, PiiMaskingError
from finbot.orchestration.ingestion_graph import build_ingestion_graph
from finbot.orchestration.ingestion_runner import IngestionRunner
from finbot.orchestration.nodes.ingestion.dependencies import IngestionDependencies
from finbot.services.document_intelligence.pii_masker import apply_masks, find_pattern_spans
from tests.fakes.harness import Harness
from tests.fakes.in_memory_unit_of_work import InMemoryUnitOfWork
from tests.unit.services.document_intelligence.snapshots import DEMO, ENGLISH, snapshot

THRESHOLD = 0.85
SCAN = (DEMO / "documents" / "salary_certificate_en.pdf").read_bytes()


class ScriptedOcr:
    """Returns ``result`` after raising ``failures`` errors of the given kind."""

    def __init__(
        self,
        result: OcrResult,
        failures: int = 0,
        error: Exception | None = None,
    ) -> None:
        self.result = result
        self.failures = failures
        self.error = error or OcrEngineError("simulated")
        self.calls = 0

    async def recognize(self, file: bytes, mime_type: str) -> OcrResult:
        self.calls += 1
        if self.failures:
            self.failures -= 1
            raise self.error
        return self.result


class PatternMasker:
    """Masks fixed-shape identifiers only; fails the first ``failures`` times."""

    def __init__(self, failures: int = 0) -> None:
        self.failures = failures

    def mask(self, text: str) -> MaskedText:
        if self.failures:
            self.failures -= 1
            raise PiiMaskingError("simulated")
        return apply_masks(text, list(find_pattern_spans(text)))


class Pipeline:
    def __init__(self, harness: Harness, ocr: ScriptedOcr, masker: PatternMasker) -> None:
        self.harness = harness
        self.ocr = ocr
        dependencies = IngestionDependencies(
            unit_of_work=lambda: InMemoryUnitOfWork(harness.store),
            blob_store=harness.blobs,
            cipher=harness.cipher,
            ocr_engine=ocr,
            masker=masker,
            field_protector=harness.field_protector,
            clock=harness.clock,
            confidence_threshold=THRESHOLD,
        )
        self.runner = IngestionRunner(dependencies, build_ingestion_graph(dependencies))

    async def upload(self, file: bytes = SCAN) -> FinancialDocument:
        user = await self.harness.register_with_consent()
        return await self.harness.documents.upload(
            UploadCommand(user.user_id, DocumentType.SALARY_CERTIFICATE, 2026, file)
        )

    def job_id(self) -> UUID:
        (job,) = self.harness.store.state.jobs.values()
        return job.job_id

    def document(self, document_id: UUID) -> FinancialDocument:
        return self.harness.store.state.documents[document_id]

    def actions(self) -> list[AuditAction]:
        return [entry.action for entry in self.harness.store.state.audit]


def pipeline_for(
    harness: Harness,
    *,
    ocr: ScriptedOcr | None = None,
    masker: PatternMasker | None = None,
) -> Pipeline:
    return Pipeline(harness, ocr or ScriptedOcr(snapshot(ENGLISH)), masker or PatternMasker())
