"""Record what the real OCR engine reads from each demo certificate.

The snapshots let the field extractor be unit-tested against genuine
PaddleOCR output - including its misreadings - without loading the models
in every test. Re-run after changing OCR models or the demo fixtures; the
``models`` test suite checks the live engine still reads the same values.

Usage (from backend/): uv run python -m scripts.record_ocr_snapshots
"""

from __future__ import annotations

import asyncio
import json
import sys
from dataclasses import asdict
from pathlib import Path

from finbot.services.document_intelligence.ocr_engine import PaddleOcrEngine
from finbot.services.document_intelligence.page_renderer import detect_mime_type

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "demo"
OUTPUT = FIXTURES / "ocr"
VARIANTS = (
    "salary_certificate_en.pdf",
    "salary_certificate_ur.png",
    "salary_certificate_roman_ur.jpg",
)


async def record() -> None:
    """Read each certificate and write its OCR result as JSON."""
    engine = PaddleOcrEngine()
    OUTPUT.mkdir(exist_ok=True)
    for name in VARIANTS:
        data = (FIXTURES / "documents" / name).read_bytes()
        mime_type = detect_mime_type(data)
        if mime_type is None:
            raise SystemExit(f"{name}: unsupported fixture")
        result = await engine.recognize(data, mime_type)
        target = OUTPUT / f"{Path(name).stem}.json"
        target.write_text(
            json.dumps(asdict(result), ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        sys.stdout.write(f"wrote {target.name}: {sum(len(p.lines) for p in result.pages)} lines\n")


if __name__ == "__main__":
    asyncio.run(record())
