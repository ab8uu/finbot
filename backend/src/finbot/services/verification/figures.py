from __future__ import annotations

import re
from decimal import Decimal

_LOCAL_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_NUMBER = r"\d[\d,]*(?:\.\d+)?"
_MAGNITUDES = {
    "thousand": Decimal(1_000),
    "k": Decimal(1_000),
    "ہزار": Decimal(1_000),
    "lakh": Decimal(100_000),
    "lakhs": Decimal(100_000),
    "lac": Decimal(100_000),
    "lacs": Decimal(100_000),
    "لاکھ": Decimal(100_000),
    "million": Decimal(1_000_000),
    "milion": Decimal(1_000_000),
    "millon": Decimal(1_000_000),
    "mln": Decimal(1_000_000),
    "mn": Decimal(1_000_000),
    "m": Decimal(1_000_000),
    "crore": Decimal(10_000_000),
    "crores": Decimal(10_000_000),
    "cr": Decimal(10_000_000),
    "کروڑ": Decimal(10_000_000),
    "billion": Decimal(1_000_000_000),
    "bn": Decimal(1_000_000_000),
}
_NUMBER_WITH_MAGNITUDE = re.compile(
    rf"({_NUMBER})(?:\s*({'|'.join(sorted(_MAGNITUDES, key=len, reverse=True))})(?![^\W\d_]))?",
    re.IGNORECASE,
)
_UNITS = {
    word: value
    for value, word in enumerate(
        [
            "zero",
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
            "thirteen",
            "fourteen",
            "fifteen",
            "sixteen",
            "seventeen",
            "eighteen",
            "nineteen",
        ]
    )
}
_TENS = {
    word: 10 * value
    for value, word in enumerate(
        ["_", "_", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
    )
    if word != "_"
}
_SCALES = {
    "hundred": 100,
    "thousand": 1_000,
    "lakh": 100_000,
    "million": 1_000_000,
    "crore": 10_000_000,
}


def figures(text: str) -> set[str]:
    found: set[str] = set()
    for match in _NUMBER_WITH_MAGNITUDE.finditer(text.translate(_LOCAL_DIGITS)):
        raw, magnitude = match.group(1), match.group(2)
        value = raw.replace(",", "").rstrip(".")
        if not value:
            continue
        if magnitude:
            amount = Decimal(value) * _MAGNITUDES[magnitude.casefold()]
            found.add(_normalised(format(amount.normalize(), "f")))
        else:
            found.add(_normalised(value))
    return found


def _normalised(value: str) -> str:
    return value.rstrip("0").rstrip(".") if "." in value else value


def figures_in_words(text: str) -> set[str]:
    found: set[str] = set()
    tokens = re.findall(r"[a-z]+|[^a-z\s]", text.lower().replace("-", " "))
    total = current = 0
    started = False
    for token in [*tokens, "."]:
        if token in _UNITS or token in _TENS:
            current += _UNITS.get(token, 0) + _TENS.get(token, 0)
            started = True
            found.add(str(current))
        elif token in _SCALES and started:
            if _SCALES[token] == 100:  # noqa: PLR2004 - "hundred" multiplies, others close a group
                current *= 100
            else:
                found.add(str(current))
                total += current * _SCALES[token]
                current = 0
            found.add(str(total + current))
        elif started:
            found.add(str(total + current))
            total = current = 0
            started = False
    return found


def known_figures(*texts: str) -> set[str]:
    joined = "\n".join(texts)
    return figures(joined) | figures_in_words(joined)
