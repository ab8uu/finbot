"""The BGE-M3 pairs teach exactly what retrieval asks, and keep the test questions unseen."""

from __future__ import annotations

import json
import random
from datetime import date
from pathlib import Path

import pytest
from training.bge_m3.dataset import (
    DATA,
    SPLITS,
    build,
    load,
    load_corpus,
    respell,
    tax_year_end,
    write,
)
from training.bge_m3.evaluate import RETRIEVAL_SET, adoption_verdict
from training.bge_m3.finetune import training_pairs, validation_set
from training.bge_m3.questions import SEEDS

from finbot.services.retrieval.corpus import load_corpus as load_application_corpus
from finbot.services.retrieval.embedding_texts import version_text

BACKEND = Path(__file__).resolve().parents[2]


def test_the_committed_data_is_what_the_generator_writes(tmp_path: Path) -> None:
    write(tmp_path)

    for name in (*SPLITS, "corpus"):
        assert (tmp_path / f"{name}.jsonl").read_bytes() == (DATA / f"{name}.jsonl").read_bytes()


def test_the_positive_text_is_exactly_what_the_index_embeds() -> None:
    application = load_application_corpus(
        (BACKEND / "corpus" / "income_tax_ordinance_2001.json").read_bytes()
    )
    versions, _, _ = load_corpus()

    assert {v.version_id: v.text for v in versions} == {
        v.version_id: version_text(v) for v in application.versions
    }


def test_every_provision_has_six_seeds_in_three_languages() -> None:
    versions, _, _ = load_corpus()

    assert set(SEEDS) == {v.provision_id for v in versions}
    for seeds in SEEDS.values():
        assert len(seeds) == 6
        assert all(len(seed) == 3 and all(seed) for seed in seeds)


def test_splits_share_no_question() -> None:
    splits = build()
    questions = {split: {row["query"] for row in splits[split]} for split in SPLITS}

    assert not questions["train"] & questions["validation"]
    assert not questions["train"] & questions["test"]
    assert not questions["validation"] & questions["test"]


def test_no_training_question_is_an_evaluation_question() -> None:
    evaluation = json.loads(RETRIEVAL_SET.read_text(encoding="utf-8"))
    asked = {
        text.casefold()
        for group in ("intents", "out_of_scope")
        for item in evaluation[group]
        for text in item["variants"].values()
    }
    generated = {row["query"].casefold() for split in SPLITS for row in build()[split]}

    assert not asked & generated


def test_the_year_in_a_question_picks_the_version_in_force() -> None:
    rows = [r for r in build()["train"] if r["provision_id"] == "ITO2001-SCH1-P1-DIV1-CL2"]
    by_year = {
        r["tax_year"]: r["version_id"] for r in rows if r["version_id"] and "2026" in r["query"]
    }

    assert by_year == {2026: "ITO2001-SCH1-P1-DIV1-CL2-TY2026"}
    later = {r["version_id"] for r in rows if r["version_id"] and "2027" in r["query"]}
    assert later == {"ITO2001-SCH1-P1-DIV1-CL2-TY2027"}


def test_only_training_roman_urdu_is_respelled_and_paired_with_topics() -> None:
    splits = build()

    assert any(r["version_id"] is None for r in splits["train"])
    for split in ("validation", "test"):
        assert all(r["version_id"] is not None for r in splits[split])
    # Validation and test hold one question per seed, language and year: nothing added.
    assert len(splits["test"]) == len({(r["query"], r["tax_year"]) for r in splits["test"]})


def test_respelling_keeps_punctuation_and_capitals() -> None:
    rng = random.Random(1)  # noqa: S311 - a reproducible test, not crypto

    respelled = {respell("Kya meri tankhwah par tax hai?", rng) for _ in range(40)}

    assert "Kya meri tankhwah par tax hai?" in respelled
    assert any(text.startswith(("Kia ", "Kiya ")) for text in respelled)
    assert all(text.endswith("?") for text in respelled)


def test_the_trainer_and_validator_read_the_written_splits() -> None:
    pairs = training_pairs(limit=4)
    queries, corpus, relevant = validation_set()

    assert len(pairs["anchor"]) == len(pairs["positive"]) == 4
    assert set(corpus) == {row["version_id"] for row in load("corpus")}
    assert all(relevant[key] <= set(corpus) for key in queries)


def _report(roman_urdu: float, others: float = 1.0, mrr: float = 0.8) -> dict[str, object]:
    by_language = {
        "EN": {"recall@5": others},
        "UR": {"recall@5": others},
        "ROMAN_UR": {"recall@5": roman_urdu},
    }
    one = {"overall": {"mrr": mrr}, "by_language": by_language}
    return {"held_out": one, "retrieval_set": one}


@pytest.mark.parametrize(
    ("candidate", "adopt"),
    [
        (_report(0.9), True),
        (_report(0.7), False),
        (_report(0.9, others=0.95), False),
        (_report(0.9, mrr=0.7), False),
    ],
)
def test_the_adoption_rule_needs_roman_urdu_to_rise_and_nothing_to_fall(
    candidate: dict[str, object], adopt: bool
) -> None:
    verdict = adoption_verdict(_report(0.7), candidate)

    assert verdict["adopt"] is adopt


def test_tax_years_end_on_30_june() -> None:
    assert tax_year_end(2027) == date(2027, 6, 30)
