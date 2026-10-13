"""Comparing OCR text with known labels despite OCR noise and Urdu spelling variants.

Urdu has several code points for one letter (Arabic yeh/kaf/heh versus their
Urdu forms), and OCR models return whichever their training data used. Text
is folded to one form before comparison, then compared by similarity ratio
rather than equality, because a label read with one wrong letter is still
the label.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

# Arabic yeh, alef maksura, kaf, heh and teh marbuta, folded to their Urdu forms.
_URDU_FORMS = str.maketrans(
    {0x064A: 0x06CC, 0x0649: 0x06CC, 0x0643: 0x06A9, 0x0647: 0x06C1, 0x0629: 0x06C1}
)
_NOISE = re.compile(r"[^\w\s]")
LEADING_MATCH_DISCOUNT = 0.95


def fold(text: str) -> str:
    """Lower-case, one form per Urdu letter, punctuation removed, spaces collapsed."""
    folded = _NOISE.sub(" ", text.translate(_URDU_FORMS).lower())
    return " ".join(folded.split())


def similarity(text: str, label: str) -> float:
    """How alike two strings are after folding, from 0 to 1."""
    return SequenceMatcher(None, fold(text), fold(label)).ratio()


def best_similarity(text: str, labels: tuple[str, ...]) -> float:
    """The closest match between ``text`` and any of ``labels``."""
    return max((similarity(text, label) for label in labels), default=0.0)


def leading_similarity(text: str, labels: tuple[str, ...]) -> float:
    """Like ``best_similarity``, but also matching a label at the START of a longer line.

    "Tax Year 2026 (01-07-2025 to 30-06-2026)" carries its value after the
    label without a colon. Comparing the label with the line's leading words
    finds it; the small discount keeps an exact whole-line match ahead.
    """
    words = fold(text).split()
    best = best_similarity(text, labels)
    for label in labels:
        width = len(fold(label).split())
        if len(words) > width:
            leading = " ".join(words[:width])
            best = max(best, LEADING_MATCH_DISCOUNT * similarity(leading, label))
    return best


def label_part(text: str) -> str:
    """The text before a colon, which is where an inline label ends."""
    return text.split(":", 1)[0]
