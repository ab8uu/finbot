"""Measure multi-source reconciliation (FR-REC-01 to FR-REC-04, UC-08 Qualities).

On the seeded set of ``scripts/multi_source_eval_data.py`` - salary
certificates, withholding certificates and invoices against a bank export
and a scanned statement that overlaps it - this reports:

* pairing precision, recall and F1 for exact matching only, exact plus
  fuzzy, and all three with semantic matching, so "higher F1 than the exact
  and fuzzy-only baselines" is measured for every document kind;
* per finding type, how many planted discrepancies were reported (recall)
  and how many reported ones were planted (precision), with the whole run
  as the worker does it - alignment, the three matchers and classification;
* how many duplicates the overlap between the two sources would have
  produced without alignment, and how many it produces with it;
* the time for 5,000 records from two sources against UC-08's two minutes.

The development split was used while building; the test split (its own
seed) is scored once and reported. Writes
``docs/evaluation/d-multi-source-reconciliation.json``.

Usage (from backend/): uv run python -m scripts.evaluate_multi_source
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from collections import Counter
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

from finbot.domain.enums import FindingType
from finbot.domain.models.reconciliation import Thresholds
from finbot.services.reconciliation.alignment import align_sources
from finbot.services.reconciliation.discrepancy_classifier import reconcile
from finbot.services.reconciliation.exact_matcher import exact_scores
from finbot.services.reconciliation.fuzzy_matcher import fuzzy_scores
from finbot.services.reconciliation.matching import CandidateRecord, candidate_pairs
from finbot.services.reconciliation.scorer import assign, best_per_pair, merge
from scripts.evaluate_reconciliation import Models
from scripts.multi_source_eval_data import DEV_SEED, TEST_SEED, MultiSourceCase, build_cases

BACKEND = Path(__file__).resolve().parents[1]
OUTPUT = BACKEND.parent / "docs" / "evaluation" / "d-multi-source-reconciliation.json"
SPLITS = {"dev": (DEV_SEED, 30), "test": (TEST_SEED, 60)}
PERFORMANCE_RECORDS = 5_000
TARGET_SECONDS = 120
CONFIGURATIONS = ("exact", "exact+fuzzy", "exact+fuzzy+semantic")
DOCUMENT_FINDINGS = (
    FindingType.MISSING,
    FindingType.INCONSISTENT_AMOUNT,
    FindingType.TAX_FIELD_MISMATCH,
    FindingType.DUPLICATE,
)


async def _evaluate(cases: Sequence[MultiSourceCase], models: Models) -> dict[str, Any]:
    thresholds = Thresholds()
    tolerance = thresholds.amount_tolerance
    pairing = {name: Counter[str]() for name in CONFIGURATIONS}
    by_kind = {name: Counter[str]() for name in CONFIGURATIONS}
    findings = Counter[str]()
    overlap = Counter[str]()
    for case in cases:
        aligned = align_sources(case.records)
        entries = [entry for document in case.documents for entry in document.entries()]
        pairs = candidate_pairs(entries, aligned.records)
        exact, fuzzy = exact_scores(pairs, tolerance), fuzzy_scores(pairs, tolerance)
        semantic = await models.semantic(pairs, tolerance)
        outputs = {
            "exact": [exact],
            "exact+fuzzy": [exact, fuzzy],
            "exact+fuzzy+semantic": [exact, fuzzy, semantic],
        }
        kinds = {
            entry.ref: f"{entry.kind.value}/{case.styles.get(entry.ref, '-')}" for entry in entries
        }
        for name, chosen in outputs.items():
            assignments = assign(pairs, best_per_pair(merge(chosen)), thresholds)
            predicted = {a.entry.ref: a.record.record_id for a in assignments}
            for ref, record_id in predicted.items():
                pairing[name]["predicted"] += 1
                if record_id in case.answers.get(ref, ()):
                    pairing[name]["correct"] += 1
                    by_kind[name][f"{kinds[ref]}:found"] += 1
            pairing[name]["expected"] += len(case.answers)
            for ref in case.answers:
                by_kind[name][f"{kinds[ref]}:expected"] += 1
        result = reconcile(
            uuid4(),
            documents=case.documents,
            records=aligned.records,
            pairs=pairs,
            matcher_outputs=outputs["exact+fuzzy+semantic"],
            thresholds=thresholds,
        )
        reported = {
            (f.finding_type, f.left_ref)
            for f in result.findings
            if f.finding_type in DOCUMENT_FINDINGS and f.left_ref is not None
        }
        for finding_type in DOCUMENT_FINDINGS:
            planted = {p for p in case.planted if p[0] is finding_type}
            found = {r for r in reported if r[0] is finding_type}
            findings[f"{finding_type.value}:planted"] += len(planted)
            findings[f"{finding_type.value}:reported"] += len(found)
            findings[f"{finding_type.value}:correct"] += len(planted & found)
        overlap["scan_copies"] += len(case.scan_copies)
        overlap["aligned"] += aligned.aligned_count
        overlap["false_duplicates_without_alignment"] += _false_duplicates(case)
        overlap["false_duplicates_with_alignment"] += sum(
            1
            for f in result.findings
            if f.finding_type is FindingType.DUPLICATE and set(f.record_ids) & case.scan_copies
        )
    return {
        "cases": len(cases),
        "pairing": {
            name: _prf(c["correct"], c["predicted"], c["expected"]) for name, c in pairing.items()
        },
        "pairing_recall_by_kind_and_narration": {
            name: {
                kind.split(":")[0]: round(c[f"{kind.split(':')[0]}:found"] / c[kind], 3)
                for kind in sorted(c)
                if kind.endswith(":expected")
            }
            for name, c in by_kind.items()
        },
        "findings": {
            t.value: _prf(
                findings[f"{t.value}:correct"],
                findings[f"{t.value}:reported"],
                findings[f"{t.value}:planted"],
            )
            for t in DOCUMENT_FINDINGS
        },
        "alignment": dict(overlap),
    }


def _false_duplicates(case: MultiSourceCase) -> int:
    """Groups the scanned copies would form with their bank rows if both were compared."""
    keys = Counter((r.record_date, r.amount, r.description.casefold()) for r in case.records)
    copies = {
        (r.record_date, r.amount, r.description.casefold())
        for r in case.records
        if r.record_id in case.scan_copies
    }
    return sum(1 for key in copies if keys[key] > 1)


def _prf(correct: int, predicted: int, expected: int) -> dict[str, Any]:
    precision = correct / predicted if predicted else 0.0
    recall = correct / expected if expected else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "correct": correct,
        "predicted": predicted,
        "expected": expected,
    }


async def performance(models: Models) -> dict[str, Any]:
    """5,000 records from two sources against every document kind, as a run does them."""
    (case,) = build_cases(1, TEST_SEED + 1)
    records = list(case.records)
    start, index = date(2025, 7, 1), 0
    while len(records) < PERFORMANCE_RECORDS:
        on = start + timedelta(days=index % 365)
        records.append(
            CandidateRecord(
                uuid4(), records[0].import_id, len(records) + 2, on,
                -Decimal(500 + index % 9_000), f"POS PURCHASE {index % 97}",
            )
        )  # fmt: skip
        index += 1
    thresholds = Thresholds()
    started = time.perf_counter()
    aligned = align_sources(records)
    entries = [entry for document in case.documents for entry in document.entries()]
    pairs = candidate_pairs(entries, aligned.records)
    tolerance = thresholds.amount_tolerance
    exact, fuzzy = exact_scores(pairs, tolerance), fuzzy_scores(pairs, tolerance)
    semantic = await models.semantic(pairs, tolerance)
    result = reconcile(
        uuid4(),
        documents=case.documents,
        records=aligned.records,
        pairs=pairs,
        matcher_outputs=[exact, fuzzy, semantic],
        thresholds=thresholds,
    )
    seconds = round(time.perf_counter() - started, 2)
    return {
        "records": len(records),
        "documents": len(case.documents),
        "candidate_pairs": len(pairs),
        "findings": len(result.findings),
        "seconds": seconds,
        "target_seconds": TARGET_SECONDS,
        "within_target": seconds <= TARGET_SECONDS,
    }


def _markdown(results: dict[str, Any]) -> str:
    lines = []
    for split in (s for s in SPLITS if s in results):
        data = results[split]
        lines += [
            f"### {split} ({data['cases']} people)",
            "",
            "| Matching | P | R | F1 |",
            "|---|---|---|---|",
        ]
        for name, m in data["pairing"].items():
            lines.append(f"| {name} | {m['precision']} | {m['recall']} | {m['f1']} |")
        lines += ["", "| Finding | P | R | planted |", "|---|---|---|---|"]
        for name, m in data["findings"].items():
            lines.append(f"| {name} | {m['precision']} | {m['recall']} | {m['expected']} |")
        lines += ["", f"Alignment: {data['alignment']}", ""]
    speed = results["performance"]
    lines.append(f"{speed['records']} records in {speed['seconds']} s (target {TARGET_SECONDS} s).")
    return "\n".join(lines)


def main() -> None:
    """Score both splits and the speed case; write the report."""
    models = Models()
    only = sys.argv[1:] or list(SPLITS)
    results: dict[str, Any] = {"model_load_seconds": models.load_seconds}
    for split in only:
        seed, count = SPLITS[split]
        results[split] = asyncio.run(_evaluate(build_cases(count, seed), models))
    results["performance"] = asyncio.run(performance(models))
    if set(only) == set(SPLITS):
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    sys.stdout.write(_markdown({**{s: results.get(s) for s in only}, **results}) + "\n")


if __name__ == "__main__":
    main()
