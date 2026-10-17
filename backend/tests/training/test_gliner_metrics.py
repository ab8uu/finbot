"""Typed-span accuracy, privacy coverage, and the SRS 3.5 adoption rule."""

from __future__ import annotations

from typing import Any

from training.gliner.metrics import Predicted, Scoreboard, adoption_verdict

TEXT = "CNIC 03520-7718492-5 of Areeb Khan"
CNIC = (5, 20, "national identity card number")
NAME = (24, 34, "person")
EXAMPLE = {
    "text": TEXT,
    "language": "EN",
    "spans": [{"start": s, "end": e, "label": label} for s, e, label in (CNIC, NAME)],
}


def _score(*predicted: tuple[int, int, str]) -> dict[str, Any]:
    board = Scoreboard()
    board.add(EXAMPLE, [Predicted(*p) for p in predicted])
    overall: dict[str, Any] = board.report()["overall"]
    return overall


def test_exact_spans_with_the_right_label_are_correct() -> None:
    assert _score(CNIC, NAME)["f1"] == 1.0


def test_a_right_span_with_the_wrong_label_is_wrong_but_still_masks() -> None:
    result = _score((5, 20, "tax identification number"), NAME)

    assert (result["recall"], result["coverage"]) == (0.5, 1.0)


def test_masking_part_of_an_identifier_does_not_count_as_masked() -> None:
    result = _score((5, 10, "national identity card number"), NAME)

    assert result["coverage"] == 0.5


def test_two_predictions_that_together_cover_an_identifier_mask_it() -> None:
    result = _score((5, 11, "phone number"), (11, 20, "phone number"), NAME)

    assert result["coverage"] == 1.0


def test_a_prediction_touching_no_identifier_is_stray() -> None:
    assert _score(CNIC, NAME, (0, 4, "person"))["stray_predictions"] == 1


def _report(f1: float, recall: dict[str, float], coverage: float = 0.9) -> dict[str, Any]:
    return {
        "overall": {"f1": f1},
        "by_language": {
            language: {"recall": value, "coverage": coverage} for language, value in recall.items()
        },
    }


def test_a_model_that_improves_f1_and_keeps_recall_is_adopted() -> None:
    verdict = adoption_verdict(_report(0.75, {"EN": 0.7}), _report(0.9, {"EN": 0.8}))

    assert (verdict["adopt"], verdict["reasons"]) == (True, [])


def test_a_model_whose_recall_falls_in_one_language_is_refused() -> None:
    verdict = adoption_verdict(
        _report(0.75, {"EN": 0.7, "UR": 0.9}), _report(0.9, {"EN": 0.95, "UR": 0.85})
    )

    assert (verdict["adopt"], verdict["reasons"]) == (False, ["UR recall fell (0.9 -> 0.85)"])


def test_a_model_that_masks_less_is_refused_even_if_it_labels_better() -> None:
    verdict = adoption_verdict(
        _report(0.75, {"EN": 0.7}, coverage=0.95), _report(0.9, {"EN": 0.9}, coverage=0.9)
    )

    assert verdict["adopt"] is False


def test_a_model_without_better_f1_is_refused() -> None:
    assert adoption_verdict(_report(0.8, {"EN": 0.7}), _report(0.8, {"EN": 0.7}))["adopt"] is False
