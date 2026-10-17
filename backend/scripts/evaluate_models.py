"""Measure the local OCR and PII models on the demo fixtures.

For each language variant of the demo salary certificate this reports:

* field accuracy - extracted values equal to the ground truth after
  normalisation (fields whose ground truth exists only in Latin script are
  not scored on the Urdu scan);
* PII recall - of the identifiers present in the text, how many were masked,
  measured on the OCR text of the certificate and on the PII sample texts;
* over-masking - masked spans that cover no known identifier, name or address;
* time per page for OCR and for masking.

Writes ``docs/evaluation/m2-finetuned.json`` (results with the configured, fine-tuned PII model)
and prints a Markdown table. ``m2-baseline.json`` keeps the pretrained models' numbers.
The fixtures are few, so these numbers describe the demo set, not general
accuracy; the fine-tuning evaluation uses a separate held-out set.

Usage (from backend/): uv run python -m scripts.evaluate_models [output.json]
(an argument writes the results to another file instead)
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any

from finbot.domain.field_values import ValueFormatError, normalize
from finbot.domain.salary_certificate import GROSS, NET, TAX, field_specs
from finbot.services.document_intelligence.field_extractor import extract_salary_certificate
from finbot.services.document_intelligence.ocr_engine import PaddleOcrEngine
from finbot.services.document_intelligence.page_renderer import detect_mime_type
from finbot.services.document_intelligence.pii_masker import GlinerPiiMasker

BACKEND = Path(__file__).resolve().parents[1]
DEMO = BACKEND / "tests" / "fixtures" / "demo"
OUTPUT = BACKEND.parent / "docs" / "evaluation" / "m2-finetuned.json"
TAX_YEAR = 2026
VARIANTS = {
    "EN": "salary_certificate_en.pdf",
    "UR": "salary_certificate_ur.png",
    "ROMAN_UR": "salary_certificate_roman_ur.jpg",
}
# Printed in Urdu script on the Urdu certificate; the manifest holds only the Latin spelling.
LATIN_ONLY_TRUTH = {"employer_name", "employee_name", "designation"}
IDENTIFIER_FIELDS = ("employee_cnic", "employee_ntn", "employer_ntn", "employee_iban")
_COLUMN_KEYS = {GROSS: "gross", TAX: "tax", NET: "net"}


def _expected() -> dict[str, str]:
    certificate = json.loads((DEMO / "manifest.json").read_text(encoding="utf-8"))[
        "salary_certificate"
    ]
    months = {month["month"]: month for month in certificate["monthly"]}
    values = {}
    for spec in field_specs(TAX_YEAR):
        if spec.name.startswith("monthly."):
            _, period, column = spec.name.split(".")
            raw = months[period][_COLUMN_KEYS[column]]
        else:
            raw = certificate["ground_truth"][spec.name]
        values[spec.name] = normalize(spec.kind, raw)
    return values


def _canonical(kind: Any, text: str | None) -> str | None:  # noqa: ANN401 - a ValueKind
    if text is None:
        return None
    try:
        return normalize(kind, text)
    except ValueFormatError:
        return None


def _field_accuracy(ocr: Any, language: str, expected: dict[str, str]) -> dict[str, Any]:  # noqa: ANN401
    scored = right = 0
    wrong: list[str] = []
    for field in extract_salary_certificate(ocr, TAX_YEAR):
        name = field.spec.name
        if language == "UR" and name in LATIN_ONLY_TRUTH:
            continue
        scored += 1
        got = _canonical(field.spec.kind, field.raw_text)
        truth = expected[name]
        if got is not None and got.casefold() == truth.casefold():
            right += 1
        else:
            wrong.append(name)
    return {
        "scored": scored,
        "correct": right,
        "accuracy": round(right / scored, 3),
        "wrong": wrong,
    }


def _recall(masked_text: str, identifiers: list[str]) -> dict[str, Any]:
    present = list(identifiers)
    leaked = [value for value in present if value in masked_text]
    masked = len(present) - len(leaked)
    return {
        "identifiers": len(present),
        "masked": masked,
        "recall": round(masked / len(present), 3),
    }


async def evaluate() -> dict[str, Any]:
    """Run every measurement and return the results."""
    expected = _expected()
    truth = json.loads((DEMO / "manifest.json").read_text(encoding="utf-8"))["salary_certificate"][
        "ground_truth"
    ]
    samples = json.loads((DEMO / "pii_samples.json").read_text(encoding="utf-8"))["samples"]
    engine = PaddleOcrEngine()
    masker = GlinerPiiMasker()
    engine.warm_up()
    masker.warm_up()
    results: dict[str, Any] = {"tax_year": TAX_YEAR, "languages": {}}
    for language, name in VARIANTS.items():
        data = (DEMO / "documents" / name).read_bytes()
        mime_type = detect_mime_type(data) or ""
        started = time.perf_counter()
        ocr = await engine.recognize(data, mime_type)
        ocr_seconds = time.perf_counter() - started
        started = time.perf_counter()
        masked = masker.mask(ocr.text)
        mask_seconds = time.perf_counter() - started
        sample = next(s for s in samples if s["language"] == language)
        sample_masked = masker.mask(sample["text"])
        known = [truth[field] for field in IDENTIFIER_FIELDS] + [truth["employee_name"]]
        over_masked = [
            ocr.text[span.start : span.end]
            for span in masked.spans
            if not any(value in ocr.text[span.start : span.end] for value in known)
        ]
        results["languages"][language] = {
            "fields": _field_accuracy(ocr, language, expected),
            "pii_on_certificate": _recall(masked.text, [truth[f] for f in IDENTIFIER_FIELDS]),
            "pii_on_samples": _recall(
                sample_masked.text, [identifier["value"] for identifier in sample["identifiers"]]
            ),
            "spans_masked_on_certificate": len(masked.spans),
            "spans_over_masked": len(over_masked),
            "seconds_ocr_per_page": round(ocr_seconds / len(ocr.pages), 1),
            "seconds_masking": round(mask_seconds, 2),
        }
    return results


def _markdown(results: dict[str, Any]) -> str:
    rows = [
        "| Language | Field accuracy | PII recall (certificate) | PII recall (samples) "
        "| Over-masked spans | OCR s/page | Masking s |",
        "|---|---|---|---|---|---|---|",
    ]
    for language, r in results["languages"].items():
        rows.append(
            f"| {language} | {r['fields']['correct']}/{r['fields']['scored']} "
            f"({r['fields']['accuracy']:.0%}) | {r['pii_on_certificate']['recall']:.0%} "
            f"| {r['pii_on_samples']['recall']:.0%} | {r['spans_over_masked']} "
            f"| {r['seconds_ocr_per_page']} | {r['seconds_masking']} |"
        )
    return "\n".join(rows)


def main() -> None:
    """Evaluate, save the JSON and print the table; an argument names another output file."""
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else OUTPUT
    results = asyncio.run(evaluate())
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    sys.stdout.write(_markdown(results) + "\n")


if __name__ == "__main__":
    main()
