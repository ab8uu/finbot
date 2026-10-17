"""Scoring a PII detector against the annotated sentences, and the adoption rule.

Two views of the same predictions, because the masker cares about both:

* **typed spans** - a prediction counts only if its boundaries and its label
  are both exactly right. Precision, recall and F1 over these are the model's
  accuracy, and F1 is what fine-tuning must improve (SRS 3.5).
* **coverage** - a gold identifier counts as masked when the predicted spans,
  of any label, together cover every character of it. This is the privacy
  view: a CNIC tagged as an NTN is still masked, and masking only part of an
  identifier is a leak (UC-05 E2.3).

Predictions that touch no gold identifier are counted too: over-masking
hides text from later steps, the safe failure, but it has a cost.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class Predicted:
    """One span the model returned."""

    start: int
    end: int
    label: str


@dataclass
class _Tally:
    gold: int = 0
    predicted: int = 0
    correct: int = 0
    covered: int = 0
    stray: int = 0

    def result(self) -> dict[str, Any]:
        precision = self.correct / self.predicted if self.predicted else 0.0
        recall = self.correct / self.gold if self.gold else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        return {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "coverage": round(self.covered / self.gold, 4) if self.gold else 0.0,
            "gold": self.gold,
            "predicted": self.predicted,
            "correct": self.correct,
            "stray_predictions": self.stray,
        }


@dataclass
class Scoreboard:
    """Accumulates sentences; reports overall, by language and by label."""

    overall: _Tally = field(default_factory=_Tally)
    by_language: dict[str, _Tally] = field(default_factory=lambda: defaultdict(_Tally))
    by_label: dict[str, _Tally] = field(default_factory=lambda: defaultdict(_Tally))

    def add(self, example: Mapping[str, Any], predictions: Iterable[Predicted]) -> None:
        """Score one sentence."""
        text, language = example["text"], example["language"]
        gold = [(s["start"], s["end"], s["label"]) for s in example["spans"]]
        predicted = list(predictions)
        masked = _masked_characters(predicted)
        exact = {(p.start, p.end, p.label) for p in predicted}
        for start, end, label in gold:
            covered = all(i in masked or text[i].isspace() for i in range(start, end))
            for tally in (self.overall, self.by_language[language], self.by_label[label]):
                tally.gold += 1
                tally.correct += (start, end, label) in exact
                tally.covered += covered
        for p in predicted:
            stray = not any(p.start < end and start < p.end for start, end, _ in gold)
            for tally in (self.overall, self.by_language[language], self.by_label[p.label]):
                tally.predicted += 1
                tally.stray += stray

    def report(self) -> dict[str, Any]:
        """Every view as plain numbers, ready for JSON."""
        return {
            "overall": self.overall.result(),
            "by_language": {k: v.result() for k, v in sorted(self.by_language.items())},
            "by_label": {k: v.result() for k, v in sorted(self.by_label.items())},
        }


def _masked_characters(predicted: Sequence[Predicted]) -> set[int]:
    return {i for p in predicted for i in range(p.start, p.end)}


def adoption_verdict(baseline: Mapping[str, Any], candidate: Mapping[str, Any]) -> dict[str, Any]:
    """SRS 3.5: adopt only if F1 improves without recall falling in any language.

    Recall is checked both ways - typed recall and coverage - since a model
    that labels better but masks less would be a privacy regression.
    """
    reasons = []
    f1_before, f1_after = baseline["overall"]["f1"], candidate["overall"]["f1"]
    if f1_after <= f1_before:
        reasons.append(f"overall F1 did not improve ({f1_before} -> {f1_after})")
    for language, before in baseline["by_language"].items():
        after = candidate["by_language"][language]
        for measure in ("recall", "coverage"):
            if after[measure] < before[measure]:
                reasons.append(f"{language} {measure} fell ({before[measure]} -> {after[measure]})")
    return {"adopt": not reasons, "reasons": reasons, "f1_before": f1_before, "f1_after": f1_after}
