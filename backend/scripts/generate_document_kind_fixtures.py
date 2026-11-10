"""Render the synthetic withholding certificates and invoices, then OCR them.

Usage (from backend/):  uv run --group fixtures python -m scripts.generate_document_kind_fixtures

Writes tests/fixtures/documents/: one degraded scan per kind and language,
``truth.json`` with the printed values, and ``ocr/`` with what the real
PaddleOCR engine reads from each scan, so the extractor is unit-tested on
genuine OCR output - misreadings included - without loading the models.
"""

from __future__ import annotations

import asyncio
import json
import random
import sys
from dataclasses import asdict
from pathlib import Path

from finbot.services.document_intelligence.ocr_engine import PaddleOcrEngine
from scripts import document_kind_templates as templates
from scripts.generate_demo_fixtures import degrade_scan, render_page, save_variant

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "documents"
SEED = 20261110
FORMATS = {"en": ("pdf", "application/pdf"), "ur": ("png", "image/png"),
           "roman_ur": ("jpg", "image/jpeg")}  # fmt: skip
# (file stem, kind, its wordings, renderer, "Label: value" layout)
SETS = (
    ("withholding_certificate", "withholding_certificate", templates.WITHHOLDING_WORDS,
     templates.render_withholding_html, False),
    ("invoice", "invoice", templates.INVOICE_WORDS, templates.render_invoice_html, False),
    # Held out: rendered once and scored, never used to adjust the extractor.
    ("holdout_withholding_certificate", "withholding_certificate",
     templates.HOLDOUT_WITHHOLDING_WORDS, templates.render_withholding_html, True),
    ("holdout_invoice", "invoice", templates.HOLDOUT_INVOICE_WORDS,
     templates.render_invoice_html, True),
    # Second held-out set: built after the first had been used to find bugs.
    ("holdout2_withholding_certificate", "withholding_certificate",
     templates.HOLDOUT2_WITHHOLDING_WORDS, templates.render_withholding_html, True),
    ("holdout2_invoice", "invoice", templates.HOLDOUT2_INVOICE_WORDS,
     templates.render_invoice_html, False),
)  # fmt: skip


async def generate() -> None:
    """Render, degrade, save and read every variant."""
    rng = random.Random(SEED)  # noqa: S311 - deterministic image noise, not crypto
    engine = PaddleOcrEngine()
    (FIXTURE_DIR / "ocr").mkdir(parents=True, exist_ok=True)
    for stem, _, variants, render, inline in SETS:
        for language, words in variants.items():
            extension, mime_type = FORMATS[language]
            png, boxes = await render_page(render(words, inline=inline))
            # No smudge: these test reading, the demo certificate tests low confidence.
            scan = degrade_scan(png, {"x": -99, "y": -99, "width": 1, "height": 1}, rng)
            path = FIXTURE_DIR / f"{stem}_{language}.{extension}"
            save_variant(scan, path, mime_type)
            result = await engine.recognize(path.read_bytes(), mime_type)
            (FIXTURE_DIR / "ocr" / f"{stem}_{language}.json").write_text(
                json.dumps(asdict(result), ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
            )
            sys.stdout.write(f"{path.name}: {len(boxes)} fields drawn\n")
    truth = {
        "tax_year": 2026,
        "withholding_certificate": templates.withholding_values(),
        "invoice": templates.invoice_values(),
    }
    (FIXTURE_DIR / "truth.json").write_text(
        json.dumps(truth, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    asyncio.run(generate())
