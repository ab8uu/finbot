"""The ingestion graph and its runner, end to end over in-memory stores.

The real nodes and services run on the real English demo scan. Only the two
models are replaced: OCR returns the recorded PaddleOCR output, and masking
uses the deterministic patterns. Failures are injected to exercise UC-04
E3.4 (three attempts) and UC-05 E1.2 (masking is a hard stop).
"""

from __future__ import annotations

from datetime import timedelta

import pytest

from finbot.domain.enums import (
    AuditAction,
    DocumentStatus,
    JobStatus,
    RejectionReason,
)
from finbot.domain.models.document import (
    MASKED_TEXT_PART,
    part_context,
    part_ref,
)
from finbot.domain.models.extracted_field import EncryptedText, ProtectedIdentifier
from finbot.interfaces.ocr_engine import BoundingBox, OcrLine, OcrPage, OcrResult
from finbot.orchestration.ingestion_runner import RunOutcome
from finbot.orchestration.job_records import JobSweeper
from tests.fakes.harness import Harness
from tests.fakes.ingestion import (
    THRESHOLD,
    PatternMasker,
    ScriptedOcr,
    pipeline_for,
)
from tests.unit.services.document_intelligence.images import encoded, text_page
from tests.unit.services.document_intelligence.snapshots import ENGLISH, snapshot


async def test_the_demo_certificate_needs_review_for_its_smudged_total(harness: Harness) -> None:
    pipeline = pipeline_for(harness)
    document = await pipeline.upload()

    result = await pipeline.runner.run(pipeline.job_id())

    fields = {f.field_name: f for f in harness.store.state.fields[document.document_id]}
    assert result.outcome is RunOutcome.FINISHED
    assert pipeline.document(document.document_id).status is DocumentStatus.NEEDS_REVIEW
    assert [name for name, f in fields.items() if f.is_flagged(THRESHOLD)] == ["total_tax_deducted"]


async def test_identifiers_are_stored_as_digests_and_names_encrypted(harness: Harness) -> None:
    pipeline = pipeline_for(harness)
    document = await pipeline.upload()

    await pipeline.runner.run(pipeline.job_id())

    fields = {f.field_name: f for f in harness.store.state.fields[document.document_id]}
    cnic = fields["employee_cnic"].original
    name = fields["employee_name"].original
    assert isinstance(cnic, ProtectedIdentifier)
    assert cnic.last4 == "92-5"
    assert isinstance(name, EncryptedText)
    assert b"Areeb" not in name.ciphertext


async def test_each_value_keeps_its_region_as_page_fractions(harness: Harness) -> None:
    pipeline = pipeline_for(harness)
    document = await pipeline.upload()

    await pipeline.runner.run(pipeline.job_id())

    total = next(
        f
        for f in harness.store.state.fields[document.document_id]
        if f.field_name == "total_tax_deducted"
    )
    assert total.source_region is not None
    assert 0.6 < total.source_region.x < 0.8
    assert 0.0 < total.source_region.width < 0.2


async def test_the_masked_copy_is_stored_encrypted_without_identifiers(harness: Harness) -> None:
    pipeline = pipeline_for(harness)
    document = await pipeline.upload()

    await pipeline.runner.run(pipeline.job_id())

    stored = pipeline.document(document.document_id)
    assert stored.wrapped_data_key is not None
    assert stored.storage_ref is not None
    key = harness.cipher.unwrap(stored.wrapped_data_key)
    sealed = harness.blobs.blobs[part_ref(stored.storage_ref, MASKED_TEXT_PART)]
    masked = harness.cipher.decrypt(
        key, sealed, context=part_context(document.document_id, MASKED_TEXT_PART)
    ).decode()
    assert "[CNIC]" in masked
    assert "03520-7718492-5" not in masked


async def test_every_step_is_audited_in_order(harness: Harness) -> None:
    pipeline = pipeline_for(harness)
    await pipeline.upload()

    await pipeline.runner.run(pipeline.job_id())

    assert pipeline.actions()[-4:] == [
        AuditAction.DOCUMENT_UPLOADED,
        AuditAction.DOCUMENT_MASKED,
        AuditAction.DOCUMENT_EXTRACTION_STARTED,
        AuditAction.DOCUMENT_NEEDS_REVIEW,
    ]


async def test_the_masking_audit_records_counts_not_values(harness: Harness) -> None:
    pipeline = pipeline_for(harness)
    await pipeline.upload()

    await pipeline.runner.run(pipeline.job_id())

    masked = next(e for e in harness.store.state.audit if e.action is AuditAction.DOCUMENT_MASKED)
    assert set(masked.details) == {"document_id", "masked_spans", "masked_types"}
    assert "03520" not in str(masked.details)


async def test_a_cleanly_read_certificate_is_extracted_without_review(harness: Harness) -> None:
    # The recorded reading of the demo certificate, on a page with no smudge.
    clean_page = encoded(text_page(size=(1191, 1684)), "PNG")
    pipeline = pipeline_for(harness)
    document = await pipeline.upload(clean_page)

    await pipeline.runner.run(pipeline.job_id())

    stored = pipeline.document(document.document_id)
    assert stored.status is DocumentStatus.EXTRACTED
    assert stored.confidence_score is not None
    assert stored.confidence_score >= THRESHOLD
    assert pipeline.actions()[-1] is AuditAction.DOCUMENT_EXTRACTED


async def test_a_blurred_scan_is_rejected_without_running_ocr(harness: Harness) -> None:
    ocr = ScriptedOcr(snapshot(ENGLISH))
    pipeline = pipeline_for(harness, ocr=ocr)
    document = await pipeline.upload(encoded(text_page(blur=6), "PNG"))

    result = await pipeline.runner.run(pipeline.job_id())

    stored = pipeline.document(document.document_id)
    assert result.outcome is RunOutcome.FINISHED
    assert (stored.status, stored.rejection_reason) == (
        DocumentStatus.REJECTED,
        RejectionReason.IMAGE_QUALITY_TOO_LOW,
    )
    assert ocr.calls == 0


async def test_another_kind_of_document_is_rejected(harness: Harness) -> None:
    lines = tuple(
        OcrLine(text, 0.99, BoundingBox(50, 50 + 40 * i, 600, 75 + 40 * i))
        for i, text in enumerate(("Account Statement", "SALARY CREDIT", "Closing balance"))
    )
    statement = OcrResult((OcrPage(1, 1191, 1684, lines),))
    pipeline = pipeline_for(harness, ocr=ScriptedOcr(statement))
    document = await pipeline.upload()

    await pipeline.runner.run(pipeline.job_id())

    assert pipeline.document(document.document_id).rejection_reason is (
        RejectionReason.UNSUPPORTED_DOCUMENT_TYPE
    )


async def test_ocr_is_retried_and_then_succeeds(harness: Harness) -> None:
    pipeline = pipeline_for(harness, ocr=ScriptedOcr(snapshot(ENGLISH), failures=2))
    document = await pipeline.upload()
    job_id = pipeline.job_id()

    outcomes = [(await pipeline.runner.run(job_id)).outcome for _ in range(3)]

    job = harness.store.state.jobs[job_id]
    assert outcomes == [RunOutcome.RETRY, RunOutcome.RETRY, RunOutcome.FINISHED]
    assert (job.status, job.attempt_count) == (JobStatus.SUCCEEDED, 3)
    assert pipeline.document(document.document_id).status is DocumentStatus.NEEDS_REVIEW
    assert pipeline.actions().count(AuditAction.DOCUMENT_PROCESSING_RETRIED) == 2


async def test_a_retry_waits_longer_each_time(harness: Harness) -> None:
    pipeline = pipeline_for(harness, ocr=ScriptedOcr(snapshot(ENGLISH), failures=2))
    await pipeline.upload()
    job_id = pipeline.job_id()

    waits = [(await pipeline.runner.run(job_id)).retry_in_seconds for _ in range(2)]

    assert waits[0] < waits[1]


@pytest.mark.parametrize(
    ("ocr_failures", "masker_failures", "reason"),
    [
        (3, 0, RejectionReason.OCR_FAILED),
        (0, 3, RejectionReason.MASKING_FAILED),
    ],
)
async def test_after_three_failures_the_document_is_rejected(
    harness: Harness, ocr_failures: int, masker_failures: int, reason: RejectionReason
) -> None:
    pipeline = pipeline_for(
        harness,
        ocr=ScriptedOcr(snapshot(ENGLISH), failures=ocr_failures),
        masker=PatternMasker(failures=masker_failures),
    )
    document = await pipeline.upload()
    job_id = pipeline.job_id()

    outcomes = [(await pipeline.runner.run(job_id)).outcome for _ in range(3)]

    stored = pipeline.document(document.document_id)
    assert outcomes == [RunOutcome.RETRY, RunOutcome.RETRY, RunOutcome.GAVE_UP]
    assert (stored.status, stored.rejection_reason) == (DocumentStatus.REJECTED, reason)
    assert harness.store.state.jobs[job_id].status is JobStatus.FAILED


async def test_a_masking_failure_stores_no_masked_copy(harness: Harness) -> None:
    pipeline = pipeline_for(harness, masker=PatternMasker(failures=3))
    document = await pipeline.upload()

    await pipeline.runner.run(pipeline.job_id())

    assert not any(ref.endswith(MASKED_TEXT_PART) for ref in harness.blobs.blobs)
    assert pipeline.document(document.document_id).status is DocumentStatus.UPLOADED


async def test_an_unexpected_error_is_retried_like_any_failure(harness: Harness) -> None:
    pipeline = pipeline_for(
        harness, ocr=ScriptedOcr(snapshot(ENGLISH), failures=1, error=RuntimeError("bug"))
    )
    await pipeline.upload()

    first = await pipeline.runner.run(pipeline.job_id())
    second = await pipeline.runner.run(pipeline.job_id())

    assert (first.outcome, second.outcome) == (RunOutcome.RETRY, RunOutcome.FINISHED)


async def test_a_document_discarded_before_processing_ends_the_job(harness: Harness) -> None:
    ocr = ScriptedOcr(snapshot(ENGLISH))
    pipeline = pipeline_for(harness, ocr=ocr)
    document = await pipeline.upload()
    job_id = pipeline.job_id()
    await harness.documents.discard(document.user_id, document.document_id)

    result = await pipeline.runner.run(job_id)

    assert result.outcome is RunOutcome.SKIPPED
    assert ocr.calls == 0


async def test_a_finished_job_is_not_run_again(harness: Harness) -> None:
    ocr = ScriptedOcr(snapshot(ENGLISH))
    pipeline = pipeline_for(harness, ocr=ocr)
    await pipeline.upload()
    job_id = pipeline.job_id()
    await pipeline.runner.run(job_id)

    again = await pipeline.runner.run(job_id)

    assert again.outcome is RunOutcome.SKIPPED
    assert ocr.calls == 1


async def test_a_run_interrupted_after_masking_resumes(harness: Harness) -> None:
    pipeline = pipeline_for(harness)
    document = await pipeline.upload()
    store = harness.store.state
    store.documents[document.document_id] = store.documents[document.document_id].moved_to(
        DocumentStatus.MASKED
    )

    await pipeline.runner.run(pipeline.job_id())

    assert pipeline.document(document.document_id).status is DocumentStatus.NEEDS_REVIEW


async def test_stalled_jobs_are_found_for_requeueing(harness: Harness) -> None:
    pipeline = pipeline_for(harness)
    await pipeline.upload()
    harness.clock.advance(timedelta(minutes=3))

    sweeper = JobSweeper(harness.unit_of_work, harness.clock)

    assert [job.job_id for job in await sweeper.stalled_jobs()] == [pipeline.job_id()]
