from __future__ import annotations

import re
from difflib import SequenceMatcher

_URDU_FORMS = str.maketrans(
    {0x064A: 0x06CC, 0x0649: 0x06CC, 0x0643: 0x06A9, 0x0647: 0x06C1, 0x0629: 0x06C1}
)
_NOISE = re.compile(r"[^\w\s]")
LEADING_MATCH_DISCOUNT = 0.95


def fold(text: str) -> str:
    folded = _NOISE.sub(" ", text.translate(_URDU_FORMS).lower())
    return " ".join(folded.split())


def similarity(text: str, label: str) -> float:
    return SequenceMatcher(None, fold(text), fold(label)).ratio()


def best_similarity(text: str, labels: tuple[str, ...]) -> float:
    return max((similarity(text, label) for label in labels), default=0.0)


def leading_similarity(text: str, labels: tuple[str, ...]) -> float:
    words = fold(text).split()
    best = best_similarity(text, labels)
    for label in labels:
        width = len(fold(label).split())
        if len(words) > width:
            leading = " ".join(words[:width])
            best = max(best, LEADING_MATCH_DISCOUNT * similarity(leading, label))
    return best


def label_part(text: str) -> str:
    return text.split(":", 1)[0]
