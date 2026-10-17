"""Build the synthetic PII dataset: ``python -m training.gliner.dataset`` (from backend/).

Writes ``training/gliner/data/{train,validation,test}.jsonl``. Each line is one
sentence with both annotations a tool may need:

* ``text`` and ``spans`` - character offsets and labels, used for scoring;
* ``tokenized_text`` and ``ner`` - GLiNER's training format: words split
  exactly as GLiNER splits them, and inclusive ``[first, last, label]`` word
  indices for every entity.

The splits never share a template, and validation and test use names
training never sees. The same seed always writes the same bytes.
"""

from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from training.gliner import templates, values
from training.gliner.labels import LABELS, LANGUAGES, MAX_SPAN_WORDS, WORD_PATTERN

SEED = 20261017
DATA_DIR = Path(__file__).resolve().parent / "data"
SPLITS = {
    "train": (templates.TRAIN_TEMPLATES, 3000, False),
    "validation": (templates.VALIDATION_TEMPLATES, 600, True),
    "test": (templates.TEST_TEMPLATES, 600, True),
}
# Latin-script lines are sometimes all capitals, as on many printed certificates.
UPPER_CASE_SHARE = 0.15
_PLACEHOLDER = re.compile(r"\{(\w+)\}")
_WORDS = re.compile(WORD_PATTERN)


@dataclass(frozen=True, slots=True)
class Span:
    """One labelled entity: character offsets into the sentence."""

    start: int
    end: int
    kind: str


def render(template: str, fill: dict[str, str]) -> tuple[str, list[Span]]:
    """The sentence, and where each entity placeholder's value landed in it."""
    pieces: list[str] = []
    spans: list[Span] = []
    cursor, length = 0, 0
    for match in _PLACEHOLDER.finditer(template):
        literal = template[cursor : match.start()]
        pieces.append(literal)
        length += len(literal)
        value = fill[match.group(1)]
        if match.group(1) in LABELS:
            spans.append(Span(length, length + len(value), match.group(1)))
        pieces.append(value)
        length += len(value)
        cursor = match.end()
    pieces.append(template[cursor:])
    return "".join(pieces), spans


def word_spans(text: str, spans: list[Span]) -> tuple[list[str], list[list[Any]]]:
    """GLiNER's words and each entity as inclusive word indices; entities must align."""
    words = list(_WORDS.finditer(text))
    starts = {word.start(): index for index, word in enumerate(words)}
    ends = {word.end(): index for index, word in enumerate(words)}
    ner: list[list[Any]] = []
    for span in spans:
        first, last = starts.get(span.start), ends.get(span.end)
        if first is None or last is None:
            raise ValueError(f"{span.kind} does not align with word boundaries in {text!r}")
        if last - first + 1 > MAX_SPAN_WORDS:
            raise ValueError(f"{span.kind} is longer than {MAX_SPAN_WORDS} words")
        ner.append([first, last, LABELS[span.kind]])
    return [word.group() for word in words], ner


def _fill(rng: random.Random, language: str, *, held_out: bool) -> dict[str, str]:
    fill = values.context(rng, language)
    for kind, generate in values.FIXED_SHAPE.items():
        fill[kind] = generate(rng, language)
    fill["name"] = values.person(rng, language, held_out=held_out)
    fill["email"] = values.email(rng, language, held_out=held_out)
    return fill


def example(
    rng: random.Random, language: str, template_id: int, *, held_out: bool
) -> dict[str, Any]:
    """One sentence from one template, annotated both ways."""
    template = templates.TEMPLATES[language][template_id]
    text, spans = render(template, _fill(rng, language, held_out=held_out))
    if language != "UR" and rng.random() < UPPER_CASE_SHARE:
        text = text.upper()
    tokens, ner = word_spans(text, spans)
    return {
        "language": language,
        "template": template_id,
        "text": text,
        "spans": [{"start": s.start, "end": s.end, "label": LABELS[s.kind]} for s in spans],
        "tokenized_text": tokens,
        "ner": ner,
    }


def build_split(name: str, seed: int = SEED) -> list[dict[str, Any]]:
    """Every example of one split, the languages and templates evenly represented."""
    template_ids, size, held_out = SPLITS[name]
    rng = random.Random(f"{seed}:{name}")  # noqa: S311 - reproducible synthetic data, not crypto
    examples = []
    for index in range(size):
        language = LANGUAGES[index % len(LANGUAGES)]
        template_id = template_ids[(index // len(LANGUAGES)) % len(template_ids)]
        examples.append(
            {"id": f"{name}-{index:04d}", **example(rng, language, template_id, held_out=held_out)}
        )
    return examples


def write(directory: Path = DATA_DIR, seed: int = SEED) -> dict[str, int]:
    """Write every split as JSON Lines; returns the sentence count of each."""
    directory.mkdir(parents=True, exist_ok=True)
    counts = {}
    for name in SPLITS:
        rows = build_split(name, seed)
        lines = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        (directory / f"{name}.jsonl").write_text(lines, encoding="utf-8", newline="\n")
        counts[name] = len(rows)
    return counts


def load(name: str, directory: Path = DATA_DIR) -> list[dict[str, Any]]:
    """Read one split back."""
    text = (directory / f"{name}.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line]


if __name__ == "__main__":
    print(write())  # noqa: T201 - a command-line tool's summary
