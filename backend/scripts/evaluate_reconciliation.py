"""Measure reconciliation accuracy and speed (UC-08 Qualities, brief section 11 M3).

Accuracy: on a seeded synthetic set (``scripts/reconciliation_eval_data.py``)
whose answer key says which record pays which certified month, the pairing
is scored as precision, recall and F1 for three configurations - exact
matching only, exact plus fuzzy, and all three with semantic matching - so
the claim "higher F1 than the exact and fuzzy-only baselines" is measured,
not asserted. Recall is also broken down by how the statement named the
employer, which shows where each method earns its place.

Speed: one statement of 5,000 records goes through exactly what a run does
after loading - blocking, the three matchers (with real masking and real
BGE-M3 embeddings), the merge and the classification - against UC-08's
two-minute target. Model loading is timed separately; it happens once per
worker, not once per run.

Writes ``docs/evaluation/m3-reconciliation.json`` and prints a Markdown table.

Usage (from backend/): uv run python -m scripts.evaluate_reconciliation
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from uuid import uuid4

from finbot.domain.models.reconciliation import Thresholds
from finbot.infrastructure.embedding.local_embedding_service import LocalEmbeddingService
from finbot.orchestration.nodes.reconciliation.match import masked_texts
from finbot.services.document_intelligence.pii_masker import GlinerPiiMasker
from finbot.services.reconciliation.discrepancy_classifier import reconcile
from finbot.services.reconciliation.exact_matcher import exact_scores
from finbot.services.reconciliation.fuzzy_matcher import fuzzy_scores
from finbot.services.reconciliation.matching import CandidatePair, MethodScore, candidate_pairs
from finbot.services.reconciliation.scorer import assign, best_per_pair, merge
from finbot.services.reconciliation.semantic_matcher import SemanticMatcher, worth_embedding
from scripts.reconciliation_eval_data import SEED, Case, build_cases, large_statement

BACKEND = Path(__file__).resolve().parents[1]
OUTPUT = BACKEND.parent / "docs" / "evaluation" / "m3-reconciliation.json"
CASES = 60
PERFORMANCE_RECORDS = 5_000
TARGET_SECONDS = 120
CONFIGURATIONS = ("exact", "exact+fuzzy", "exact+fuzzy+semantic")


class Models:
    """The real masker and embedding model, loaded once."""

    def __init__(self) -> None:
        """Load both models now, and time it."""
        started = time.perf_counter()
        self.masker = GlinerPiiMasker()
        self.masker.warm_up()
        self.embeddings = LocalEmbeddingService()
        self.embeddings.warm_up()
        self.load_seconds = round(time.perf_counter() - started, 1)

    async def semantic(
        self, pairs: Sequence[CandidatePair], tolerance: float
    ) -> tuple[MethodScore, ...]:
        """What the semantic branch does: mask the texts worth embedding, then score."""
        worth = [pair for pair in pairs if worth_embedding(pair, tolerance)]
        masked = await asyncio.to_thread(masked_texts, self.masker, worth)
        return await SemanticMatcher(self.embeddings).scores(worth, masked, tolerance)


async def _outputs(case: Case, models: Models, thresholds: Thresholds) -> dict[str, Any]:
    entries = case.certificate.entries()
    pairs = candidate_pairs(entries, case.records)
    tolerance = thresholds.amount_tolerance
    exact, fuzzy = exact_scores(pairs, tolerance), fuzzy_scores(pairs, tolerance)
    semantic = await models.semantic(pairs, tolerance)
    return {
        "pairs": pairs,
        "exact": [exact],
        "exact+fuzzy": [exact, fuzzy],
        "exact+fuzzy+semantic": [exact, fuzzy, semantic],
    }


def _score_case(
    case: Case, pairs: Sequence[CandidatePair], outputs: list[Any], thresholds: Thresholds
) -> tuple[int, int, int, Counter[str], Counter[str]]:
    assignments = assign(pairs, best_per_pair(merge(outputs)), thresholds)
    predicted = {a.entry.ref: a.record.record_id for a in assignments}
    correct = sum(
        1 for ref, record_id in predicted.items() if record_id in case.answers.get(ref, ())
    )
    found, total = Counter[str](), Counter[str]()
    for ref, answer in case.answers.items():
        total[case.styles[ref]] += 1
        if predicted.get(ref) in answer:
            found[case.styles[ref]] += 1
    return correct, len(predicted), len(case.answers), found, total


async def accuracy(models: Models) -> dict[str, Any]:
    """Precision, recall and F1 of the pairing, per configuration, over the synthetic set."""
    thresholds = Thresholds()
    totals = {name: [0, 0, 0] for name in CONFIGURATIONS}
    by_style = {name: (Counter[str](), Counter[str]()) for name in CONFIGURATIONS}
    for case in build_cases(CASES):
        outputs = await _outputs(case, models, thresholds)
        for name in CONFIGURATIONS:
            correct, predicted, truth, found, total = _score_case(
                case, outputs["pairs"], outputs[name], thresholds
            )
            for index, value in enumerate((correct, predicted, truth)):
                totals[name][index] += value
            by_style[name][0].update(found)
            by_style[name][1].update(total)
    return {
        name: _metrics(
            correct=totals[name][0],
            predicted=totals[name][1],
            truth=totals[name][2],
            found=by_style[name][0],
            total=by_style[name][1],
        )
        for name in CONFIGURATIONS
    }


def _metrics(
    *, correct: int, predicted: int, truth: int, found: Counter[str], total: Counter[str]
) -> dict[str, Any]:
    precision = correct / predicted if predicted else 0.0
    recall = correct / truth if truth else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
        "pairs_predicted": predicted,
        "pairs_correct": correct,
        "pairs_expected": truth,
        "recall_by_narration": {
            style: round(found[style] / count, 3) for style, count in sorted(total.items())
        },
    }


async def performance(models: Models) -> dict[str, Any]:
    """Blocking, the three matchers, the merge and classification over 5,000 records."""
    case = large_statement(PERFORMANCE_RECORDS)
    thresholds = Thresholds()
    started = time.perf_counter()
    entries = case.certificate.entries()
    pairs = candidate_pairs(entries, case.records)
    tolerance = thresholds.amount_tolerance
    exact, fuzzy = exact_scores(pairs, tolerance), fuzzy_scores(pairs, tolerance)
    semantic = await models.semantic(pairs, tolerance)
    result = reconcile(
        uuid4(),
        certificates=[case.certificate],
        records=case.records,
        pairs=pairs,
        matcher_outputs=[exact, fuzzy, semantic],
        thresholds=thresholds,
    )
    seconds = round(time.perf_counter() - started, 2)
    return {
        "records": len(case.records),
        "candidate_pairs": len(pairs),
        "pairs_embedded": len(semantic),
        "findings": len(result.findings),
        "seconds": seconds,
        "target_seconds": TARGET_SECONDS,
        "within_target": seconds <= TARGET_SECONDS,
    }


def _markdown(results: dict[str, Any]) -> str:
    lines = [
        "| Configuration | Precision | Recall | F1 |",
        "|---|---|---|---|",
    ]
    for name, metrics in results["accuracy"].items():
        lines.append(f"| {name} | {metrics['precision']} | {metrics['recall']} | {metrics['f1']} |")
    speed = results["performance"]
    lines.append("")
    lines.append(
        f"{speed['records']} records in {speed['seconds']} s "
        f"(target {speed['target_seconds']} s); models loaded in {results['model_load_seconds']} s."
    )
    return "\n".join(lines)


def main() -> None:
    """Run both measurements, write the JSON report and print a summary."""
    models = Models()
    results = {
        "seed": SEED,
        "cases": CASES,
        "thresholds": {"match": 0.85, "probable": 0.6, "amount_tolerance": 0.1},
        "model_load_seconds": models.load_seconds,
        "accuracy": asyncio.run(accuracy(models)),
        "performance": asyncio.run(performance(models)),
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sys.stdout.write(_markdown(results) + "\n")


if __name__ == "__main__":
    main()
