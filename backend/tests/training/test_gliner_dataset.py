"""The synthetic PII set is reproducible, correctly labelled, and safe to publish."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
from training.gliner import dataset, templates
from training.gliner.labels import LABELS, MAX_SPAN_WORDS, WORD_PATTERN
from training.gliner.pools import FAMILY_NAMES, GIVEN_NAMES, split_pool

from finbot.services.document_intelligence.pii_masker import GLINER_LABELS

SPLITS = ("train", "validation", "test")


@pytest.fixture(scope="module")
def committed() -> dict[str, list[dict[str, Any]]]:
    return {name: dataset.load(name) for name in SPLITS}


def test_training_uses_exactly_the_labels_the_masker_asks_for() -> None:
    assert set(LABELS.values()) == set(GLINER_LABELS)


def test_the_committed_files_are_what_the_seed_produces(tmp_path: Path) -> None:
    dataset.write(tmp_path)

    for name in SPLITS:
        assert (tmp_path / f"{name}.jsonl").read_bytes() == (
            dataset.DATA_DIR / f"{name}.jsonl"
        ).read_bytes()


def test_the_splits_never_share_a_template() -> None:
    train, validation, test = (
        set(templates.TRAIN_TEMPLATES),
        set(templates.VALIDATION_TEMPLATES),
        set(templates.TEST_TEMPLATES),
    )

    assert train.isdisjoint(validation)
    assert train.isdisjoint(test)
    assert validation.isdisjoint(test)


def test_every_split_holds_every_label_in_every_language(
    committed: dict[str, list[dict[str, Any]]],
) -> None:
    for rows in committed.values():
        for language in ("EN", "UR", "ROMAN_UR"):
            labels = {n[2] for r in rows if r["language"] == language for n in r["ner"]}
            assert labels == set(LABELS.values())


def test_every_entity_lines_up_with_its_words(
    committed: dict[str, list[dict[str, Any]]],
) -> None:
    words = re.compile(WORD_PATTERN)
    for rows in committed.values():
        for row in rows:
            text = str(row["text"])
            tokens = [m.group() for m in words.finditer(text)]
            assert tokens == row["tokenized_text"]
            for span, (first, last, label) in zip(row["spans"], row["ner"], strict=True):
                assert " ".join(tokens[first : last + 1]).replace(" ", "") == text[
                    span["start"] : span["end"]
                ].replace(" ", "")
                assert label == span["label"]
                assert last - first + 1 <= MAX_SPAN_WORDS


def test_held_out_splits_use_names_training_never_sees() -> None:
    trained = {g[0] for g in split_pool(GIVEN_NAMES, held_out=False)}
    trained |= {f[0] for f in split_pool(FAMILY_NAMES, held_out=False)}
    held_out = {g[0] for g in split_pool(GIVEN_NAMES, held_out=True)}
    held_out |= {f[0] for f in split_pool(FAMILY_NAMES, held_out=True)}

    assert not trained & held_out


def _values(rows: list[dict[str, Any]], label: str) -> list[str]:
    return [
        str(r["text"])[s["start"] : s["end"]]
        for r in rows
        for s in r["spans"]
        if s["label"] == label
    ]


_LATIN = str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")


def test_no_identifier_could_belong_to_a_real_person(
    committed: dict[str, list[dict[str, Any]]],
) -> None:
    rows = [row for split in committed.values() for row in split]

    cnics = [
        v.translate(_LATIN).replace("-", "") for v in _values(rows, "national identity card number")
    ]
    ntns = [
        v.translate(_LATIN).replace("-", "") for v in _values(rows, "tax identification number")
    ]
    ibans = [v.replace(" ", "") for v in _values(rows, "bank account number")]
    emails = _values(rows, "email address")
    assert all(v.startswith("0") and len(v) == 13 for v in cnics)
    assert all(v.startswith("0") and len(v) == 8 for v in ntns)
    assert all(v.upper().startswith("PK00") for v in ibans)
    assert all(v.lower().endswith(".test") for v in emails)
