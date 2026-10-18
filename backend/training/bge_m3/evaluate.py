"""Score a BGE-M3 model on dated retrieval: ``python -m training.bge_m3.evaluate``.

Each question is ranked against the provision versions in force on 30 June of
its tax year, exactly as the retrieval index filters them, by cosine
similarity alone - no topics, no graph - so the score is the model's own.

Two question sets are scored:

* ``held_out`` - the dataset's test split: seeds never trained on;
* ``retrieval_set`` - the M4 retrieval evaluation questions
  (tests/fixtures/retrieval/questions.json), written separately from the
  training seeds; a question passes when every expected version is in the
  top five.

The adoption rule (``adoption_verdict``) applies to both.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any

from training.bge_m3.dataset import BACKEND, DATA, LANGUAGES, load, tax_year_end

BASE_MODEL = "BAAI/bge-m3"
BASE_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # pragma: allowlist secret
RETRIEVAL_SET = BACKEND / "tests" / "fixtures" / "retrieval" / "questions.json"
TOP_K = 5
MAX_SEQUENCE_TOKENS = 512


def _in_force(row: dict[str, Any], day: date) -> bool:
    ends = row["effective_to"]
    return date.fromisoformat(row["effective_from"]) <= day and (
        ends is None or day <= date.fromisoformat(ends)
    )


def _ranked(scores: Sequence[float], corpus: Sequence[dict[str, Any]], day: date) -> list[str]:
    candidates = [
        (s, row["version_id"]) for s, row in zip(scores, corpus, strict=True) if _in_force(row, day)
    ]
    return [version_id for _, version_id in sorted(candidates, key=lambda c: (-c[0], c[1]))]


def _similarities(
    model: Any,  # noqa: ANN401 - a SentenceTransformer, loosely typed
    queries: list[str],
    corpus: Sequence[dict[str, Any]],
) -> list[list[float]]:
    documents = model.encode(
        [row["text"] for row in corpus], normalize_embeddings=True, batch_size=16
    )
    asked = model.encode(queries, normalize_embeddings=True, batch_size=16)
    return (asked @ documents.T).tolist()  # type: ignore[no-any-return]


def _summary(rows: list[tuple[str, dict[str, float]]]) -> dict[str, Any]:
    def mean(language: str | None, metric: str) -> float:
        values = [m[metric] for lang, m in rows if language is None or lang == language]
        return round(sum(values) / len(values), 3)

    metrics = sorted({metric for _, m in rows for metric in m})
    return {
        "questions": len(rows),
        "overall": {metric: mean(None, metric) for metric in metrics},
        "by_language": {
            language: {metric: mean(language, metric) for metric in metrics}
            for language in LANGUAGES
        },
    }


def score_held_out(model: Any, split: str = "test", directory: Path = DATA) -> dict[str, Any]:  # noqa: ANN401
    """Recall at 1 and 5 and reciprocal rank of the right version, per language."""
    rows = [r for r in load(split, directory) if r["version_id"] is not None]
    corpus = load("corpus", directory)
    similarities = _similarities(model, [r["query"] for r in rows], corpus)
    results = []
    for row, scores in zip(rows, similarities, strict=True):
        ranked = _ranked(scores, corpus, tax_year_end(row["tax_year"]))
        rank = ranked.index(row["version_id"]) + 1
        results.append(
            (
                row["language"],
                {"recall@1": float(rank == 1), "recall@5": float(rank <= TOP_K), "mrr": 1 / rank},
            )
        )
    return _summary(results)


def score_retrieval_set(
    model: Any,  # noqa: ANN401
    questions: Path = RETRIEVAL_SET,
    directory: Path = DATA,
) -> dict[str, Any]:
    """Share of the M4 questions whose expected versions are all in the top five."""
    data = json.loads(questions.read_text(encoding="utf-8"))
    asked = [
        (item, language, text)
        for item in data["intents"]
        for language, text in item["variants"].items()
    ]
    corpus = load("corpus", directory)
    similarities = _similarities(model, [text for _, _, text in asked], corpus)
    results = []
    for (item, language, _), scores in zip(asked, similarities, strict=True):
        ranked = _ranked(scores, corpus, tax_year_end(item["tax_year"]))
        expected = set(item["expected"])
        first = min(ranked.index(v) for v in expected) + 1
        results.append(
            (
                language,
                {
                    "all_found@5": float(expected <= set(ranked[:TOP_K])),
                    "recall@5": len(expected & set(ranked[:TOP_K])) / len(expected),
                    "mrr": 1 / first,
                },
            )
        )
    return _summary(results)


def report(model: Any, name: str, revision: str | None) -> dict[str, Any]:  # noqa: ANN401
    """Both question sets for one model."""
    return {
        "model": name,
        "revision": revision,
        "held_out": score_held_out(model),
        "retrieval_set": score_retrieval_set(model),
    }


def adoption_verdict(baseline: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    """SRS 3.5: adopt only if the model measurably beats the unmodified one.

    On both question sets: Roman Urdu recall at 5 must rise, recall at 5 must
    not fall in English or Urdu, and the overall reciprocal rank must not fall.
    """
    reasons = []
    for questions in ("held_out", "retrieval_set"):
        before, after = baseline[questions], candidate[questions]
        if (
            after["by_language"]["ROMAN_UR"]["recall@5"]
            <= before["by_language"]["ROMAN_UR"]["recall@5"]
        ):
            reasons.append(f"{questions}: Roman Urdu recall@5 did not rise")
        for language in ("EN", "UR"):
            if (
                after["by_language"][language]["recall@5"]
                < before["by_language"][language]["recall@5"]
            ):
                reasons.append(f"{questions}: {language} recall@5 fell")
        if after["overall"]["mrr"] < before["overall"]["mrr"]:
            reasons.append(f"{questions}: overall MRR fell")
    return {"adopt": not reasons, "reasons": reasons}


def load_model(name: str, revision: str | None, *, local_files_only: bool) -> Any:  # noqa: ANN401
    """A SentenceTransformer, truncating at the length the retrieval index uses."""
    from sentence_transformers import SentenceTransformer  # noqa: PLC0415 - heavy import

    model = SentenceTransformer(name, revision=revision, local_files_only=local_files_only)
    model.max_seq_length = MAX_SEQUENCE_TOKENS
    return model


def main() -> None:
    """Score one model and write its report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=BASE_MODEL)
    parser.add_argument("--revision", default=None)
    parser.add_argument("--local-files-only", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    model = load_model(args.model, args.revision, local_files_only=args.local_files_only)
    result = report(model, args.model, args.revision)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    summary = {k: result[k]["by_language"] for k in ("held_out", "retrieval_set")}
    print(json.dumps(summary, indent=2))  # noqa: T201 - a command-line tool's summary


if __name__ == "__main__":
    main()
