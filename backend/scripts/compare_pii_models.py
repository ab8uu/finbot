"""Compare the pretrained and fine-tuned PII detectors on real text the training never saw.

The fine-tuning test set is synthetic, so it cannot show whether the gains
hold on what FinBot actually masks. This compares the two models on:

* the recorded OCR text of the three demo certificates (English, Urdu and
  Roman Urdu scans, with OCR's misreadings and layout), and
* the three PII sample texts,

scoring every known identifier and name found verbatim in the text. Each model
runs on its own, with no pattern matcher, so the comparison is of the models;
in production the patterns are added on top of either.

Writes ``docs/evaluation/gliner-real-text.json`` and prints a Markdown table.

Usage (from backend/): uv run python -m scripts.compare_pii_models
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from training.gliner.evaluate import predict
from training.gliner.labels import LABELS
from training.gliner.metrics import Scoreboard

from finbot.services.document_intelligence.pii_masker import (
    DEFAULT_GLINER_MODEL,
    DEFAULT_GLINER_REVISION,
    PRETRAINED_GLINER_MODEL,
)

BACKEND = Path(__file__).resolve().parents[1]
DEMO = BACKEND / "tests" / "fixtures" / "demo"
OUTPUT = BACKEND.parent / "docs" / "evaluation" / "gliner-real-text.json"
CERTIFICATES = {"EN": "en", "UR": "ur", "ROMAN_UR": "roman_ur"}
CERTIFICATE_FIELDS = {
    "employee_cnic": "cnic",
    "employee_ntn": "ntn",
    "employer_ntn": "ntn",
    "employee_iban": "iban",
    "employee_name": "name",
}
SAMPLE_TYPES = {
    "NAME": "name",
    "CNIC": "cnic",
    "NTN": "ntn",
    "ACCOUNT": "iban",
    "EMAIL": "email",
    "PHONE": "phone",
    "ADDRESS": "address",
}


def _example(text: str, language: str, known: list[tuple[str, str]]) -> dict[str, Any]:
    """Gold spans for every occurrence of each known value in the text."""
    spans = []
    for value, kind in known:
        start = text.find(value)
        while start != -1:
            spans.append({"start": start, "end": start + len(value), "label": LABELS[kind]})
            start = text.find(value, start + len(value))
    return {"text": text, "language": language, "spans": spans}


def examples() -> list[dict[str, Any]]:
    """The certificates' OCR text and the PII samples, each with its gold spans."""
    manifest = json.loads((DEMO / "manifest.json").read_text(encoding="utf-8"))
    truth = manifest["salary_certificate"]["ground_truth"]
    found = []
    for language, suffix in CERTIFICATES.items():
        ocr = json.loads(
            (DEMO / "ocr" / f"salary_certificate_{suffix}.json").read_text(encoding="utf-8")
        )
        text = "\n".join(line["text"] for page in ocr["pages"] for line in page["lines"])
        known = [(truth[field], kind) for field, kind in CERTIFICATE_FIELDS.items()]
        found.append(_example(text, language, known))
    samples = json.loads((DEMO / "pii_samples.json").read_text(encoding="utf-8"))["samples"]
    for sample in samples:
        known = [(i["value"], SAMPLE_TYPES[i["type"]]) for i in sample["identifiers"]]
        found.append(_example(sample["text"], sample["language"], known))
    return found


def score(model_name: str, revision: str | None) -> dict[str, Any]:
    """One model's report over every real text."""
    from gliner import GLiNER  # noqa: PLC0415 - heavy, and only this command needs it

    model = GLiNER.from_pretrained(model_name, revision=revision, local_files_only=True)
    texts = examples()
    board = Scoreboard()
    for example, predicted in zip(texts, predict(model, [t["text"] for t in texts]), strict=True):
        board.add(example, predicted)
    return {"model": model_name, "revision": revision, **board.report()}


def _markdown(results: dict[str, Any]) -> str:
    rows = [
        "| Model | Language | F1 | Recall | Coverage | Stray spans |",
        "|---|---|---|---|---|---|",
    ]
    for name, report in results.items():
        for language, r in report["by_language"].items():
            rows.append(
                f"| {name} | {language} | {r['f1']} | {r['recall']} | {r['coverage']}"
                f" | {r['stray_predictions']} |"
            )
        o = report["overall"]
        rows.append(
            f"| {name} | all | {o['f1']} | {o['recall']} | {o['coverage']}"
            f" | {o['stray_predictions']} |"
        )
    return "\n".join(rows)


def main() -> None:
    """Score both models, save the JSON and print the table."""
    results = {
        "pretrained": score(PRETRAINED_GLINER_MODEL, None),
        "fine_tuned": score(DEFAULT_GLINER_MODEL, DEFAULT_GLINER_REVISION),
    }
    OUTPUT.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sys.stdout.write(_markdown(results) + "\n")


if __name__ == "__main__":
    main()
