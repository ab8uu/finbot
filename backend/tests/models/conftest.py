"""The real local models, loaded once per test session.

These tests prove the things fakes cannot: that PaddleOCR reads our
certificates, that GLiNER plus the patterns mask every identifier in all
three languages, and that BGE-M3 recognises a payer across scripts. Model
weights come from the local cache (in CI, a cached download), never from a
network call made by the code under test.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from finbot.infrastructure.embedding.local_embedding_service import LocalEmbeddingService
from finbot.interfaces.ocr_engine import OcrResult
from finbot.services.document_intelligence.ocr_engine import PaddleOcrEngine
from finbot.services.document_intelligence.page_renderer import detect_mime_type
from finbot.services.document_intelligence.pii_masker import GlinerPiiMasker

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "demo"
VARIANTS = (
    "salary_certificate_en.pdf",
    "salary_certificate_ur.png",
    "salary_certificate_roman_ur.jpg",
)


def manifest() -> dict[str, Any]:
    """Ground truth for the demo fixtures."""
    data: dict[str, Any] = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
    return data


def pii_samples() -> list[dict[str, Any]]:
    """Text holding every identifier type, in three languages."""
    data = json.loads((FIXTURES / "pii_samples.json").read_text(encoding="utf-8"))
    samples: list[dict[str, Any]] = data["samples"]
    return samples


def fixture_bytes(name: str) -> tuple[bytes, str]:
    """A fixture document and its detected MIME type."""
    data = (FIXTURES / "documents" / name).read_bytes()
    mime_type = detect_mime_type(data)
    assert mime_type is not None
    return data, mime_type


@pytest.fixture(scope="session")
def ocr_engine() -> PaddleOcrEngine:
    return PaddleOcrEngine()


@pytest.fixture(scope="session")
def masker() -> GlinerPiiMasker:
    return GlinerPiiMasker()


@pytest.fixture(scope="session")
def embeddings() -> LocalEmbeddingService:
    return LocalEmbeddingService()


@pytest.fixture(scope="session")
def ocr_results(ocr_engine: PaddleOcrEngine) -> dict[str, OcrResult]:
    """Each fixture read once and shared, because OCR is the slow part."""
    import asyncio  # noqa: PLC0415 - session fixtures run outside the test event loop

    results = {}
    for name in VARIANTS:
        data, mime_type = fixture_bytes(name)
        results[name] = asyncio.run(ocr_engine.recognize(data, mime_type))
    return results
