"""Fetch the local model weights: ``python -m finbot.jobs.prepare_models``.

OCR (PaddleOCR) and PII masking (GLiNER) serve document ingestion; BGE-M3
(FinBot's fine-tuned copy) serves semantic matching and retrieval.

At run time the worker loads models from the local cache only - the PII
masker refuses to download - precisely so that masking can never reach the
network. Downloading is therefore a separate, explicit step: run once by CI
before the tests, and by docker compose before the worker starts. When the
cache is already populated this finishes in seconds and downloads nothing.
"""

from __future__ import annotations

import time

from finbot.config import Environment, ModelSettings
from finbot.infrastructure.embedding.local_embedding_service import LocalEmbeddingService
from finbot.infrastructure.logging import configure_logging, get_logger
from finbot.services.document_intelligence.ocr_engine import PaddleOcrEngine
from finbot.services.document_intelligence.pii_masker import GlinerPiiMasker

_logger = get_logger(__name__)


def main() -> None:
    """Load each model once, downloading whatever the cache lacks."""
    settings = ModelSettings()
    configure_logging(
        level=settings.log_level.value,
        renders_json=settings.environment is not Environment.DEVELOPMENT,
    )
    started = time.perf_counter()
    GlinerPiiMasker(
        settings.gliner_model, revision=settings.gliner_revision or None, allow_download=True
    ).warm_up()
    _logger.info("pii_model_ready", model=settings.gliner_model, revision=settings.gliner_revision)
    PaddleOcrEngine().warm_up()
    _logger.info("ocr_models_ready")
    embeddings = LocalEmbeddingService(allow_download=True)
    embeddings.warm_up()
    _logger.info(
        "embedding_model_ready",
        model=embeddings.model_id,
        seconds=round(time.perf_counter() - started, 1),
    )


if __name__ == "__main__":
    main()
