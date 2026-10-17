"""Fine-tune GLiNER on the synthetic PII set: ``python -m training.gliner.finetune``.

Run on Google Colab with a GPU (SRS 3.5); the notebook beside this file calls
it. It trains on ``train``, keeps the checkpoint with the lowest
``validation`` loss, scores that checkpoint on the held-out ``test`` split
exactly as the baseline was scored, and writes the SRS 3.5 adoption verdict
next to the model.

Every training example carries all seven labels as candidates, so the model
learns to answer the same question the production masker asks - which of
these seven is present - including in sentences where none is.

``--max-steps`` and ``--limit`` make a seconds-long run on a CPU, used to
check the pipeline end to end before spending GPU time.
"""

from __future__ import annotations

import argparse
import json
import random
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from training.gliner.dataset import load
from training.gliner.evaluate import evaluate
from training.gliner.labels import LABELS
from training.gliner.metrics import adoption_verdict

BASE_MODEL = "urchade/gliner_multi_pii-v1"
SEED = 20261017
# GLiNER's recommended fine-tuning rates: small for the encoder, larger for the heads.
ENCODER_LR = 5e-6
HEADS_LR = 1e-5
EPOCHS = 3
BATCH_SIZE = 8
EVAL_EVERY = 100


def training_examples(split: str, limit: int | None = None) -> list[dict[str, Any]]:
    """The split in GLiNER's format, every label offered as a candidate."""
    rows = load(split)[:limit] if limit else load(split)
    labels = list(LABELS.values())
    return [
        {"tokenized_text": r["tokenized_text"], "ner": r["ner"], "ner_labels": labels} for r in rows
    ]


def steps_for(examples: int, epochs: int = EPOCHS, batch_size: int = BATCH_SIZE) -> int:
    """Optimiser steps for ``epochs`` passes over ``examples``."""
    return max(1, epochs * -(-examples // batch_size))


def train(args: argparse.Namespace) -> dict[str, Any]:
    """Train, keep the best checkpoint, score it, and return the report."""
    import torch  # noqa: PLC0415 - heavy, and only this command needs it
    from gliner import GLiNER  # noqa: PLC0415

    random.seed(SEED)
    torch.manual_seed(SEED)
    on_gpu = torch.cuda.is_available()
    model = GLiNER.from_pretrained(args.base_model, local_files_only=args.local_files_only)
    train_set = training_examples("train", args.limit)
    eval_set = training_examples("validation", args.limit)
    max_steps = args.max_steps or steps_for(len(train_set))
    checkpoints = args.output / "checkpoints"
    model.train_model(
        train_dataset=train_set,
        eval_dataset=eval_set,
        output_dir=checkpoints,
        learning_rate=ENCODER_LR,
        others_lr=HEADS_LR,
        weight_decay=0.01,
        focal_loss_alpha=0.75,
        focal_loss_gamma=2,
        per_device_train_batch_size=BATCH_SIZE,
        per_device_eval_batch_size=BATCH_SIZE,
        max_steps=max_steps,
        warmup_ratio=0.1,
        eval_strategy="steps",
        eval_steps=min(EVAL_EVERY, max_steps),
        save_strategy="steps",
        save_steps=min(EVAL_EVERY, max_steps),
        save_total_limit=2,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        greater_is_better=False,
        use_cpu=not on_gpu,
        fp16=on_gpu,
        dataloader_num_workers=0,
        seed=SEED,
    )
    best = args.output / "model"
    model.save_pretrained(best)
    report: dict[str, Any] = {
        "model": str(best),
        "base_model": args.base_model,
        "training": {
            "examples": len(train_set),
            "validation_examples": len(eval_set),
            "max_steps": max_steps,
            "encoder_lr": ENCODER_LR,
            "heads_lr": HEADS_LR,
            "batch_size": BATCH_SIZE,
            "gpu": torch.cuda.get_device_name(0) if on_gpu else None,
        },
        **evaluate(model, "test"),
    }
    if args.baseline is not None and args.baseline.exists():
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
        report["verdict"] = adoption_verdict(baseline, report)
    return report


def main(argv: Sequence[str] | None = None) -> None:
    """Parse the options, train, and write ``report.json`` beside the model."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-model", default=BASE_MODEL)
    parser.add_argument("--output", type=Path, default=Path("gliner-finbot-pii"))
    parser.add_argument("--baseline", type=Path, help="the pretrained model's test report")
    parser.add_argument("--max-steps", type=int, default=None, help="override, for smoke runs")
    parser.add_argument("--limit", type=int, default=None, help="use only this many sentences")
    parser.add_argument("--local-files-only", action="store_true")
    args = parser.parse_args(argv)
    report = train(args)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    verdict = report.get("verdict", {})
    print(  # noqa: T201 - a command-line tool's summary
        f"test F1 {report['overall']['f1']}, recall {report['overall']['recall']}, "
        f"coverage {report['overall']['coverage']}; adopt: {verdict.get('adopt')}"
    )


if __name__ == "__main__":
    main()
