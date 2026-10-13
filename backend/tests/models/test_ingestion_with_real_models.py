"""The whole ingestion pipeline with the real OCR and PII models (UC-04 steps 4-10).

Stores are in memory; everything else is what the worker runs. This is the
demo's document path, proved on each language variant of the certificate.
"""

from __future__ import annotations

import pytest

from finbot.domain.enums import DocumentStatus
from finbot.domain.models.extracted_field import PlainValue, ProtectedIdentifier
from finbot.services.document_intelligence.ocr_engine import PaddleOcrEngine
from finbot.services.document_intelligence.pii_masker import GlinerPiiMasker
from tests.fakes.harness import build_harness
from tests.fakes.ingestion import pipeline_for
from tests.models.conftest import fixture_bytes

pytestmark = [
    pytest.mark.models,
    pytest.mark.filterwarnings("ignore:No ccache found:UserWarning"),
    pytest.mark.filterwarnings("ignore:`torch.jit.script` is deprecated:FutureWarning"),
    pytest.mark.filterwarnings("ignore:The `resume_download` argument is deprecated:UserWarning"),
]


@pytest.mark.parametrize(
    "variant",
    ["salary_certificate_en.pdf", "salary_certificate_ur.png", "salary_certificate_roman_ur.jpg"],
)
async def test_each_certificate_is_read_flagged_and_stored_protected(
    variant: str, ocr_engine: PaddleOcrEngine, masker: GlinerPiiMasker
) -> None:
    harness = build_harness()
    pipeline = pipeline_for(harness, ocr=ocr_engine, masker=masker)
    data, _ = fixture_bytes(variant)
    document = await pipeline.upload(data)

    await pipeline.runner.run(pipeline.job_id())

    fields = {f.field_name: f for f in harness.store.state.fields[document.document_id]}
    assert pipeline.document(document.document_id).status is DocumentStatus.NEEDS_REVIEW
    assert fields["total_tax_deducted"].is_flagged(0.85)
    assert fields["total_gross_salary"].original == PlainValue("3600000.00")
    cnic = fields["employee_cnic"].original
    assert isinstance(cnic, ProtectedIdentifier)
    assert cnic.last4 == "92-5"
