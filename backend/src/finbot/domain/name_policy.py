"""What a person's full name may contain (UC-01 step 2, UC-03).

A name is letters, in any script: "Areeb Khokhar", "عریب نواز", "José Müller",
"Zoë O'Brien-Smith", "Muhammad Ali Jr." are all names. It may also use the
characters real names use between letters: a space, a hyphen, an apostrophe
(straight or curly) and a full stop. Accents and Urdu diacritics count as part of a letter.

It may not contain digits ("Ali123"), symbols or emoji ("Ali@home", "Ali 😀"),
invisible characters, or punctuation on its own ("--", "Ali..").
It needs at least two letters and must start with a letter.

``normalize_full_name`` tidies what is kept: Unicode NFC, and runs of spaces
collapsed to one, so "  Areeb   Khokhar " is stored as "Areeb Khokhar".
"""

from __future__ import annotations

import re
import unicodedata
from enum import StrEnum

MIN_NAME_LETTERS = 2
# Joining marks allowed between letters, never two in a row.
_CURLY = chr(0x2019)  # right single quotation mark, as in D'Souza typed on a phone
_JOINERS = frozenset(" -'." + _CURLY)
_DOUBLED_JOINER = re.compile(f"[-'.{_CURLY}]{{2,}}|[-'{_CURLY}] | [-'.{_CURLY}]")


class NameViolation(StrEnum):
    """Why a name was refused; returned to the client as field-level reasons."""

    HAS_DIGITS = "name_has_digits"
    HAS_SYMBOLS = "name_has_symbols"
    TOO_FEW_LETTERS = "name_too_few_letters"


def normalize_full_name(name: str) -> str:
    """NFC, trimmed, single spaces."""
    return " ".join(unicodedata.normalize("NFC", name).split())


def _is_letter(character: str) -> bool:
    # L*: letters of any script; M*: accents and Urdu diacritics attached to them.
    return unicodedata.category(character)[0] in {"L", "M"}


def find_name_violations(name: str) -> list[NameViolation]:
    """Every rule the (normalized) name breaks; empty when it is acceptable."""
    violations: list[NameViolation] = []
    if any(unicodedata.category(c) == "Nd" or c.isdigit() for c in name):
        violations.append(NameViolation.HAS_DIGITS)
    stray = any(not _is_letter(c) and c not in _JOINERS and not c.isdigit() for c in name)
    first = name[:1]
    badly_placed = (
        first != "" and not _is_letter(first) and not first.isdigit()
    ) or _DOUBLED_JOINER.search(name)
    if stray or badly_placed:
        violations.append(NameViolation.HAS_SYMBOLS)
    if sum(1 for c in name if unicodedata.category(c)[0] == "L") < MIN_NAME_LETTERS:
        violations.append(NameViolation.TOO_FEW_LETTERS)
    return violations
