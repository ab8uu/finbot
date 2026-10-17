"""The training inputs are what the masker will ask at run time."""

from __future__ import annotations

from training.gliner.finetune import steps_for, training_examples
from training.gliner.labels import LABELS


def test_every_training_example_offers_all_seven_labels() -> None:
    examples = training_examples("train", limit=3)

    assert all(e["ner_labels"] == list(LABELS.values()) for e in examples)


def test_three_epochs_of_three_thousand_sentences_in_batches_of_eight() -> None:
    assert steps_for(3000) == 1125
