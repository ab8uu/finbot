from __future__ import annotations

import re

from rapidfuzz import fuzz

_NOT_WORD = re.compile(r"[^\w\s]")
_LEGAL_FORMS = {
    "private": "pvt",
    "limited": "ltd",
    "company": "co",
    "corporation": "corp",
    "incorporated": "inc",
    "brothers": "bros",
}
_IGNORED = frozenset({"m", "s", "ms", "messrs", "and"})
_PERCENT = 100.0
_FORM_WORDS = frozenset({*_LEGAL_FORMS.values(), "the"})
MIN_INITIALS = 3
INITIALS_SIMILARITY = 0.88


def identity_key(text: str) -> str:
    return " ".join(_NOT_WORD.sub(" ", text.casefold()).split())


def folded_name(text: str) -> str:
    words = [_LEGAL_FORMS.get(word, word) for word in identity_key(text).split()]
    return " ".join(word for word in words if word not in _IGNORED)


def contains_key(text: str, key: str) -> bool:
    if not key:
        return False
    return f" {key} " in f" {identity_key(text)} "


def initials(name: str) -> str:
    return "".join(word[0] for word in folded_name(name).split() if word not in _FORM_WORDS)


def name_similarity(name: str, text: str) -> float:
    target = folded_name(name)
    words = folded_name(text).split()
    if not target or not words:
        return 0.0
    short = initials(name)
    if len(short) >= MIN_INITIALS and short in words:
        return max(INITIALS_SIMILARITY, _closest(target, words))
    return _closest(target, words)


def _closest(target: str, words: list[str]) -> float:
    width = len(target.split())
    best = fuzz.ratio(target, " ".join(words))
    for size in range(max(1, width - 1), min(len(words), width + 1) + 1):
        for start in range(len(words) - size + 1):
            best = max(best, fuzz.ratio(target, " ".join(words[start : start + size])))
    return best / _PERCENT
