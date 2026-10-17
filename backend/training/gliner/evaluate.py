"""Score a GLiNER model on one split: ``python -m training.gliner.evaluate --model <name or path>``.

The model is queried exactly as the production masker queries it: the same
labels and the same 0.3 threshold. With ``--baseline`` the result is compared
with an earlier report and the SRS 3.5 adoption verdict is added.
"""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from training.gliner.dataset import load
from training.gliner.labels import LABELS, THRESHOLD
from training.gliner.metrics import Predicted, Scoreboard, adoption_verdict

BATCH_SIZE = 16


def predict(
    model: Any,  # noqa: ANN401 - GLiNER is untyped
    texts: Sequence[str],
    threshold: float = THRESHOLD,
) -> list[list[Predicted]]:
    """Every span the model finds in each text, in batches."""
    results = model.inference(
        list(texts), list(LABELS.values()), threshold=threshold, batch_size=BATCH_SIZE
    )
    return [
        [Predicted(int(e["start"]), int(e["end"]), str(e["label"])) for e in entities]
        for entities in results
    ]


def evaluate(model: Any, split: str = "test", threshold: float = THRESHOLD) -> dict[str, Any]:  # noqa: ANN401
    """The scoreboard of one split, with the time it took."""
    examples = load(split)
    started = time.perf_counter()
    predictions = predict(model, [e["text"] for e in examples], threshold)
    seconds = time.perf_counter() - started
    board = Scoreboard()
    for example, predicted in zip(examples, predictions, strict=True):
        board.add(example, predicted)
    return {
        "split": split,
        "sentences": len(examples),
        "threshold": threshold,
        "ms_per_sentence": round(1000 * seconds / len(examples), 1),
        **board.report(),
    }


def main(argv: Sequence[str] | None = None) -> None:
    """Load a model, score it, and write the report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Hugging Face id or local directory")
    parser.add_argument("--revision", default=None, help="pinned revision of a hub model")
    parser.add_argument("--split", default="test", choices=("train", "validation", "test"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, help="an earlier report to compare against")
    parser.add_argument("--local-files-only", action="store_true")
    args = parser.parse_args(argv)

    from gliner import GLiNER  # noqa: PLC0415 - heavy, and only this command needs it

    model = GLiNER.from_pretrained(
        args.model, revision=args.revision, local_files_only=args.local_files_only
    )
    report: dict[str, Any] = {
        "model": args.model,
        "revision": args.revision,
        **evaluate(model, args.split),
    }
    if args.baseline is not None:
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        report["verdict"] = adoption_verdict(baseline, report)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    overall = report["overall"]
    print(  # noqa: T201 - a command-line tool's summary
        f"{args.model}: F1 {overall['f1']}, recall {overall['recall']}, "
        f"coverage {overall['coverage']}, {report['ms_per_sentence']} ms/sentence"
    )


if __name__ == "__main__":
    main()
