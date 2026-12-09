from __future__ import annotations

import re
from dataclasses import dataclass

from finbot.domain.enums import QueryLanguage
from finbot.domain.tax_year import FIRST_TAX_YEAR

URDU_SHARE = 0.25
URDU_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_ROMAN_URDU = frozenset(
    [
        "hai",
        "hain",
        "ka",
        "ki",
        "ke",
        "ko",
        "se",
        "mein",
        "main",
        "aur",
        "nahi",
        "kya",
        "kaise",
        "kitna",
        "kitni",
        "hota",
        "hoti",
        "jata",
        "jati",
        "karta",
        "karna",
        "hoga",
        "liye",
        "par",
        "wala",
        "wali",
        "agar",
        "mera",
        "meri",
        "mere",
        "apni",
        "apne",
        "aap",
        "yeh",
        "woh",
        "kaun",
        "kab",
        "kyun",
        "tankhwah",
        "tankhwa",
        "saal",
        "sal",
        "hy",
        "krni",
        "karni",
        "kr",
        "kar",
        "bhi",
        "lagta",
        "lgta",
        "lagega",
        "lagay",
        "banega",
        "katta",
        "kat",
        "kaat",
        "tak",
        "walon",
        "ziada",
        "zyada",
        "sirf",
        "toh",
        "mujhe",
        "mujh",
        "hum",
        "kese",
        "kitne",
        "chahiye",
        "milta",
        "milti",
        "sakta",
        "sakti",
        "hun",
        "hoon",
        "raha",
        "rahi",
        "yaar",
        "bhai",
        "samajh",
        "samjha",
        "batao",
        "bataen",
        "kahan",
        "hotay",
        "hotey",
    ]
)
_ENGLISH = frozenset(
    [
        "the",
        "is",
        "are",
        "of",
        "and",
        "to",
        "for",
        "my",
        "on",
        "in",
        "what",
        "how",
        "who",
        "which",
        "does",
        "do",
        "can",
        "will",
        "be",
        "with",
        "from",
    ]
)
_TAX_YEAR = re.compile(
    r"(?:tax\s*year|tax\s*saal|tax\s*sal|ty|ٹیکس\s*سال)\s*(20\d{2})", re.IGNORECASE
)
_CALCULATION = (
    "how much tax",
    "how much income tax",
    "calculate",
    "compute my tax",
    "tax payable",
    "kitna tax",
    "kitna income tax",
    "tax kitna",
    "hisaab",
    "کتنا ٹیکس",
    "کتنا انکم ٹیکس",
    "حساب",
)


@dataclass(frozen=True, slots=True)
class Route:
    language: QueryLanguage
    tax_year: int | None
    wants_calculation: bool


def detect_language(text: str) -> QueryLanguage:
    letters = [c for c in text if c.isalpha()]
    if letters and sum("؀" <= c <= "ۿ" for c in letters) / len(letters) >= URDU_SHARE:
        return QueryLanguage.UR
    words = re.findall(r"[a-z']+", text.lower())
    roman = sum(w in _ROMAN_URDU for w in words)
    english = sum(w in _ENGLISH for w in words)
    return QueryLanguage.ROMAN_UR if roman > english else QueryLanguage.EN


def tax_year_in(text: str) -> int | None:
    match = _TAX_YEAR.search(text.translate(URDU_DIGITS))
    year = int(match.group(1)) if match else None
    return year if year is not None and year >= FIRST_TAX_YEAR else None


def route(text: str, *, selected_tax_year: int | None = None) -> Route:
    lowered = text.casefold()
    return Route(
        language=detect_language(text),
        tax_year=selected_tax_year if selected_tax_year is not None else tax_year_in(text),
        wants_calculation=any(phrase in lowered for phrase in _CALCULATION),
    )
