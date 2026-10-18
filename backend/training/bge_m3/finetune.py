"""Fine-tune BGE-M3 on question-provision pairs: ``python -m training.bge_m3.finetune``.

Run on Google Colab with a GPU (SRS 3.5); the notebook beside this file calls
it. It trains on ``train`` with in-batch negatives: every other provision
(and topic) in a batch is a wrong answer for each question, and no batch
holds the same text twice, so no right answer is ever counted as wrong.
The cached loss computes that over a batch of 32 in slices of 8, which fits
a T4's memory.

The checkpoint with the best validation MRR is kept, scored on both
question sets exactly as the baseline was, and the SRS 3.5 adoption verdict
is written next to it.

``--limit`` and ``--max-steps`` make a minutes-long run on a CPU, to check the
pipeline end to end before spending GPU time.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from training.bge_m3.dataset import load
from training.bge_m3.evaluate import (
    BASE_MODEL,
    BASE_REVISION,
    adoption_verdict,
    load_model,
    report,
)

SEED = 20261018
LEARNING_RATE = 1e-5
EPOCHS = 3
BATCH_SIZE = 32
MINI_BATCH_SIZE = 8
WARMUP_RATIO = 0.1


def training_pairs(limit: int | None = None) -> dict[str, list[str]]:
    """The training split as anchor and positive columns."""
    rows = load("train")[:limit] if limit else load("train")
    return {"anchor": [r["query"] for r in rows], "positive": [r["positive"] for r in rows]}


def validation_set() -> tuple[dict[str, Any], dict[str, Any], dict[str, set[str]]]:
    """Questions, provision versions and the right version of each, for checkpoint choice."""
    corpus: dict[str, Any] = {row["version_id"]: row["text"] for row in load("corpus")}
    rows = [r for r in load("validation") if r["version_id"] is not None]
    queries: dict[str, Any] = {str(i): r["query"] for i, r in enumerate(rows)}
    relevant = {str(i): {r["version_id"]} for i, r in enumerate(rows)}
    return queries, corpus, relevant


def finetune(
    output: Path,
    *,
    limit: int | None = None,
    max_steps: int = -1,
    local_files_only: bool = False,
) -> dict[str, Any]:
    """Train, keep the best checkpoint, score it and write the verdict."""
    import torch  # noqa: PLC0415
    from datasets import Dataset  # noqa: PLC0415 - training-only dependencies
    from sentence_transformers import SentenceTransformerTrainer  # noqa: PLC0415
    from sentence_transformers.sentence_transformer.evaluation import (  # noqa: PLC0415
        InformationRetrievalEvaluator,
    )
    from sentence_transformers.sentence_transformer.losses import (  # noqa: PLC0415
        CachedMultipleNegativesRankingLoss,
    )
    from sentence_transformers.sentence_transformer.training_args import (  # noqa: PLC0415
        BatchSamplers,
        SentenceTransformerTrainingArguments,
    )

    baseline_model = load_model(BASE_MODEL, BASE_REVISION, local_files_only=local_files_only)
    baseline = report(baseline_model, BASE_MODEL, BASE_REVISION)
    model = baseline_model
    queries, corpus, relevant = validation_set()
    evaluator = InformationRetrievalEvaluator(queries, corpus, relevant, name="validation")
    arguments = SentenceTransformerTrainingArguments(
        output_dir=str(output / "checkpoints"),
        num_train_epochs=EPOCHS,
        max_steps=max_steps,
        per_device_train_batch_size=BATCH_SIZE,
        learning_rate=LEARNING_RATE,
        warmup_steps=WARMUP_RATIO,  # a float is a share of all steps (Transformers 5)
        batch_sampler=BatchSamplers.NO_DUPLICATES,
        eval_strategy="epoch" if max_steps < 0 else "steps",
        eval_steps=max(max_steps, 1),
        save_strategy="epoch" if max_steps < 0 else "steps",
        save_steps=max(max_steps, 1),
        save_total_limit=1,
        load_best_model_at_end=True,
        metric_for_best_model="eval_validation_cosine_mrr@10",
        greater_is_better=True,
        fp16=torch.cuda.is_available(),
        seed=SEED,
        report_to="none",
    )
    trainer = SentenceTransformerTrainer(
        model=model,
        args=arguments,
        train_dataset=Dataset.from_dict(training_pairs(limit)),
        loss=CachedMultipleNegativesRankingLoss(model, mini_batch_size=MINI_BATCH_SIZE),
        evaluator=evaluator,
    )
    trainer.train()
    best = output / "model"
    model.save_pretrained(str(best))
    candidate = report(model, str(best), None)
    verdict = adoption_verdict(baseline, candidate)
    result = {"baseline": baseline, "fine_tuned": candidate, "verdict": verdict}
    (output / "report.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> None:
    """Command-line entry point used by the notebook."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("bge-m3-finbot"))
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--max-steps", type=int, default=-1)
    parser.add_argument("--local-files-only", action="store_true")
    args = parser.parse_args()
    result = finetune(
        args.output,
        limit=args.limit,
        max_steps=args.max_steps,
        local_files_only=args.local_files_only,
    )
    print(json.dumps(result["verdict"], indent=2))  # noqa: T201 - a command-line tool's summary


if __name__ == "__main__":
    main()
