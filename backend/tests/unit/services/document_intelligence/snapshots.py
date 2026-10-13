"""Recorded PaddleOCR output for the demo certificates, and their ground truth.

Recorded with ``scripts/record_ocr_snapshots.py``; the ``models`` suite
checks the live engine still reads the same values.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

from finbot.domain.field_values import normalize
from finbot.domain.salary_certificate import GROSS, NET, TAX, field_specs
from finbot.interfaces.ocr_engine import BoundingBox, OcrLine, OcrPage, OcrResult

DEMO = Path(__file__).resolve().parents[3] / "fixtures" / "demo"
TAX_YEAR = 2026
ENGLISH, URDU, ROMAN_URDU = "en", "ur", "roman_ur"
_COLUMN_KEYS = {GROSS: "gross", TAX: "tax", NET: "net"}


@cache
def snapshot(language: str) -> OcrResult:
    """The OCR result of ``salary_certificate_<language>``."""
    path = DEMO / "ocr" / f"salary_certificate_{language}.json"
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return OcrResult(
        tuple(
            OcrPage(
                page["number"],
                page["width"],
                page["height"],
                tuple(
                    OcrLine(line["text"], line["confidence"], BoundingBox(**line["box"]))
                    for line in page["lines"]
                ),
            )
            for page in data["pages"]
        )
    )


@cache
def expected_values() -> dict[str, str]:
    """Canonical value of every field of the demo certificate, from the manifest."""
    certificate = json.loads((DEMO / "manifest.json").read_text(encoding="utf-8"))[
        "salary_certificate"
    ]
    truth: dict[str, str] = certificate["ground_truth"]
    months = {month["month"]: month for month in certificate["monthly"]}
    values = {}
    for spec in field_specs(TAX_YEAR):
        if spec.name.startswith("monthly."):
            _, period, column = spec.name.split(".")
            raw = months[period][_COLUMN_KEYS[column]]
        else:
            raw = truth[spec.name]
        values[spec.name] = normalize(spec.kind, raw)
    return values
