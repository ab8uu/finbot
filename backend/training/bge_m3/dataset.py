"""Question-provision pairs for adapting BGE-M3 to retrieval: ``python -m training.bge_m3.dataset``.

SRS 3.5 allows BGE-M3 to be adapted "on pairs of tax questions and the
provisions that answer them", and adopted only if it measurably beats the
unmodified model. Every pair here comes from the hand-written seeds in
``questions.py`` and the curated corpus; no user question is used.

* **Splits by seed:** seeds 0-3 train, seed 4 validates, seed 5 tests. Seed
  *i* is the same question in all three languages, so a test question is
  unseen in every language.
* **Years:** a seed with ``{year}`` is asked for tax years 2026 and 2027.
  Where the provision's text changed between them, the year decides which
  version is the positive; a question naming no year gets the current one.
* **Roman Urdu spellings:** Roman Urdu has no fixed spelling ("tankhwah",
  "tankhwa", "tankhah"), which is where the pretrained model is weakest.
  Each training Roman Urdu question is added again with spellings varied at
  random. Validation and test keep the seeds as written.
* **Topics:** each training question is also paired with its provision's
  first topic, because retrieval matches questions to topics too.

The positive text is exactly what the retrieval index embeds (heading,
source title, section, text); a test checks it against the application's.
Writes ``bge_m3/data/{train,validation,test,corpus}.jsonl``, byte-identical
on every run.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from training.bge_m3.questions import SEEDS

BACKEND = Path(__file__).resolve().parents[2]
CORPUS_FILE = BACKEND / "corpus" / "income_tax_ordinance_2001.json"
DATA = Path(__file__).resolve().parent / "data"
SEED = 20261018
LANGUAGES = ("EN", "UR", "ROMAN_UR")
SPLITS = {"train": (0, 1, 2, 3), "validation": (4,), "test": (5,)}
YEARS = (2026, 2027)
CURRENT_YEAR = 2027
SPELLING_COPIES = 2
# Common alternative Roman Urdu spellings; each is swapped in with even odds.
SPELLINGS: dict[str, tuple[str, ...]] = {
    "tankhwah": ("tankhwa", "tankhah", "tankhaw"),
    "aamdani": ("amdani", "aamdni", "amdni"),
    "kaata": ("kata",),
    "kaate": ("kate",),
    "kaatna": ("katna",),
    "kya": ("kia", "kiya"),
    "hai": ("he", "hay"),
    "hain": ("hen", "hein"),
    "mein": ("main", "me"),
    "aur": ("or",),
    "zyada": ("ziada", "zayada"),
    "saal": ("sal",),
    "nahi": ("nahin", "nai"),
    "kaise": ("kese", "kaisay"),
    "liye": ("liay", "lye"),
    "sharah": ("shrah", "sharh"),
    "qabil-e-tax": ("qabil e tax", "qabile tax"),
    "atiya": ("atia", "attiya"),
    "jama": ("jamaa",),
    "hota": ("hotaa",),
    "hoga": ("hogaa",),
}


@dataclass(frozen=True, slots=True)
class Version:
    """One provision version, as the retrieval index sees it."""

    version_id: str
    provision_id: str
    text: str
    effective_from: date
    effective_to: date | None

    def in_force_on(self, day: date) -> bool:
        """True when ``day`` falls inside the version's period."""
        return self.effective_from <= day and (
            self.effective_to is None or day <= self.effective_to
        )


def tax_year_end(year: int) -> date:
    """30 June of the year named."""
    return date(year, 6, 30)


def load_corpus() -> tuple[list[Version], dict[str, str], dict[str, str]]:
    """Versions, each topic's embedded text, and each provision's first topic."""
    data = json.loads(CORPUS_FILE.read_text(encoding="utf-8"))
    topics = {t["topic_id"]: f"{t['label']}. {t['description']}" for t in data["topics"]}
    versions, first_topic = [], {}
    for provision in data["provisions"]:
        first_topic[provision["provision_id"]] = provision["topics"][0]
        for version in provision["versions"]:
            text = (
                f"{provision['heading']}. {provision['source_title']}, "
                f"{version['section_ref']}.\n{version['text']}"
            )
            ends = version["effective_to"]
            versions.append(
                Version(
                    version["version_id"],
                    provision["provision_id"],
                    text,
                    date.fromisoformat(version["effective_from"]),
                    None if ends is None else date.fromisoformat(ends),
                )
            )
    return versions, topics, first_topic


def respell(text: str, rng: random.Random) -> str:
    """The same Roman Urdu question with some words spelled another common way."""
    words = text.split(" ")
    for index, word in enumerate(words):
        bare = word.rstrip("?,;.").lower()
        if bare in SPELLINGS and rng.random() < 0.5:  # noqa: PLR2004 - even odds
            replacement = rng.choice(SPELLINGS[bare])
            if word[:1].isupper():
                replacement = replacement.capitalize()
            words[index] = replacement + word[len(bare) :]
    return " ".join(words)


def _examples(split: str, rng: random.Random) -> list[dict[str, Any]]:
    versions, topics, first_topic = load_corpus()
    rows: list[dict[str, Any]] = []
    for provision_id, seeds in SEEDS.items():
        for index in SPLITS[split]:
            for language, template in zip(LANGUAGES, seeds[index], strict=True):
                years = YEARS if "{year}" in template else (None,)
                for year in years:
                    question = template.format(year=year) if year else template
                    day = tax_year_end(year or CURRENT_YEAR)
                    (positive,) = [
                        v for v in versions if v.provision_id == provision_id and v.in_force_on(day)
                    ]
                    variants = [question]
                    if split == "train" and language == "ROMAN_UR":
                        variants += [respell(question, rng) for _ in range(SPELLING_COPIES)]
                    for text in dict.fromkeys(variants):
                        row = {
                            "query": text,
                            "positive": positive.text,
                            "provision_id": provision_id,
                            "version_id": positive.version_id,
                            "language": language,
                            "tax_year": year or CURRENT_YEAR,
                        }
                        rows.append(row)
                        if split == "train":
                            rows.append(
                                {
                                    **row,
                                    "positive": topics[first_topic[provision_id]],
                                    "version_id": None,
                                }
                            )
    return rows


def build() -> dict[str, list[dict[str, Any]]]:
    """Every split, plus the corpus each question is ranked against."""
    rng = random.Random(SEED)  # noqa: S311 - reproducible training data, not crypto
    splits = {split: _examples(split, rng) for split in SPLITS}
    versions, _, _ = load_corpus()
    splits["corpus"] = [
        {
            "version_id": v.version_id,
            "provision_id": v.provision_id,
            "text": v.text,
            "effective_from": v.effective_from.isoformat(),
            "effective_to": None if v.effective_to is None else v.effective_to.isoformat(),
        }
        for v in versions
    ]
    return splits


def write(directory: Path = DATA) -> dict[str, int]:
    """Write every split as JSON lines; return the row counts."""
    directory.mkdir(parents=True, exist_ok=True)
    counts = {}
    for name, rows in build().items():
        lines = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        (directory / f"{name}.jsonl").write_text(lines, encoding="utf-8", newline="\n")
        counts[name] = len(rows)
    return counts


def load(split: str, directory: Path = DATA) -> list[dict[str, Any]]:
    """One written split."""
    lines = (directory / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


if __name__ == "__main__":
    print(write())  # noqa: T201 - a command-line tool's summary
