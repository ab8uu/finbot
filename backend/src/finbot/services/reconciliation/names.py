"""Comparing an employer's name with what a bank statement calls it.

Two normalisations, for the two matchers that use names:

* ``identity_key`` is the exact matcher's key: case, punctuation and spacing
  are folded and nothing else, so "Zarnab Textile Mills (Private) Limited"
  and "ZARNAB TEXTILE MILLS PVT LTD" stay different keys.
* ``folded_name`` is what the fuzzy matcher compares: it also writes Pakistani
  legal forms one way ("Private Limited" and "(Pvt.) Ltd." both become
  "pvt ltd"), which is the variation that exact matching cannot see.

A statement narration usually embeds the name among other words ("SALARY
CREDIT ZARNAB TEXTILE MILLS PVT LTD 2025-07"), so the fuzzy similarity is the
best match between the name and any run of words of about its length.

Statements also shorten a name to its initials ("SAL CR ZTM"). Initials of
three letters or more, standing as a word of their own, count as a strong
but not perfect sign of the name; two letters are too common to count.
"""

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
# "M/s" (messrs) and "and" ("&" is already dropped as punctuation) carry no identity.
_IGNORED = frozenset({"m", "s", "ms", "messrs", "and"})
_PERCENT = 100.0
_FORM_WORDS = frozenset({*_LEGAL_FORMS.values(), "the"})
MIN_INITIALS = 3
INITIALS_SIMILARITY = 0.88


def identity_key(text: str) -> str:
    """Case, punctuation and spacing folded; the exact matcher's comparison key."""
    return " ".join(_NOT_WORD.sub(" ", text.casefold()).split())


def folded_name(text: str) -> str:
    """``identity_key`` with legal forms written one way and filler words dropped."""
    words = [_LEGAL_FORMS.get(word, word) for word in identity_key(text).split()]
    return " ".join(word for word in words if word not in _IGNORED)


def contains_key(text: str, key: str) -> bool:
    """Whether ``key`` occurs in ``text`` as whole words, after folding both."""
    if not key:
        return False
    return f" {key} " in f" {identity_key(text)} "


def initials(name: str) -> str:
    """The first letter of each word but the legal form: Zarnab Textile Mills -> ztm."""
    return "".join(word[0] for word in folded_name(name).split() if word not in _FORM_WORDS)


def name_similarity(name: str, text: str) -> float:
    """0 to 1: how well ``name`` matches the closest run of words in ``text``."""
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
