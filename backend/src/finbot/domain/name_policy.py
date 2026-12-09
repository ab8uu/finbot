from __future__ import annotations

import re
import unicodedata
from enum import StrEnum

MIN_NAME_LETTERS = 2
_CURLY = chr(0x2019)
_JOINERS = frozenset(" -'." + _CURLY)
_DOUBLED_JOINER = re.compile(f"[-'.{_CURLY}]{{2,}}|[-'{_CURLY}] | [-'.{_CURLY}]")


class NameViolation(StrEnum):
    HAS_DIGITS = "name_has_digits"
    HAS_SYMBOLS = "name_has_symbols"
    TOO_FEW_LETTERS = "name_too_few_letters"


def normalize_full_name(name: str) -> str:
    return " ".join(unicodedata.normalize("NFC", name).split())


def _is_letter(character: str) -> bool:
    return unicodedata.category(character)[0] in {"L", "M"}


def find_name_violations(name: str) -> list[NameViolation]:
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
