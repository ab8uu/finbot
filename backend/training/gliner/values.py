"""Generators for the identifiers and context values that fill a template.

Every identifier is built so it cannot belong to a real person (SRS 3.5):

* CNIC- and NTN-shaped numbers start with ``0``, a province code no province uses;
* IBANs carry the check digits ``00``, which no valid IBAN can have;
* email addresses sit on the reserved ``.test`` domain;
* mobile numbers follow the demo fixtures' ``555`` subscriber convention.

Formats vary the way documents do - with and without hyphens, grouped and
compact IBANs, ``+92`` and local phone numbers, Urdu digits in Urdu text - so
the model learns the identifier, not one way of writing it.
"""

from __future__ import annotations

import random
from collections.abc import Callable

from training.gliner import pools

_URDU_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
URDU_DIGIT_SHARE = 0.15
# How often each format appears; the rest of the time, the alternative.
HYPHENATED_SHARE = 0.7
GROUPED_IBAN_SHARE = 0.3
LOCAL_PHONE_SHARE, COMPACT_PHONE_SHARE = 0.5, 0.25
SINGLE_NAME_SHARE, THREE_NAMES_SHARE = 0.1, 0.2
PAISA_SHARE = 0.5


def _digits(rng: random.Random, count: int) -> str:
    return "".join(str(rng.randrange(10)) for _ in range(count))


def _maybe_urdu_digits(rng: random.Random, text: str, language: str) -> str:
    if language == "UR" and rng.random() < URDU_DIGIT_SHARE:
        return text.translate(_URDU_DIGITS)
    return text


def cnic(rng: random.Random, language: str) -> str:
    """0XXXX-XXXXXXX-X, or the same 13 digits run together."""
    body = "0" + _digits(rng, 12)
    text = f"{body[:5]}-{body[5:12]}-{body[12]}" if rng.random() < HYPHENATED_SHARE else body
    return _maybe_urdu_digits(rng, text, language)


def ntn(rng: random.Random, language: str) -> str:
    """0XXXXXX-X, or the same 8 digits run together."""
    body = "0" + _digits(rng, 7)
    text = f"{body[:7]}-{body[7]}" if rng.random() < HYPHENATED_SHARE else body
    return _maybe_urdu_digits(rng, text, language)


def iban(rng: random.Random, _language: str) -> str:
    """PK00, a four-letter bank code and sixteen digits; compact or in groups of four."""
    bank = "".join(rng.choice("ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(4))
    text = f"PK00{bank}{_digits(rng, 16)}"
    if rng.random() < GROUPED_IBAN_SHARE:
        return " ".join(text[i : i + 4] for i in range(0, len(text), 4))
    return text


def phone(rng: random.Random, language: str) -> str:
    """A mobile number in local or international form."""
    operator, line = f"3{_digits(rng, 2)}", f"555{_digits(rng, 4)}"
    roll = rng.random()
    if roll < LOCAL_PHONE_SHARE:
        text = f"0{operator}-{line}"
    elif roll < LOCAL_PHONE_SHARE + COMPACT_PHONE_SHARE:
        text = f"0{operator}{line}"
    else:
        text = f"+92 {operator} {line}"
    return _maybe_urdu_digits(rng, text, language)


def person(rng: random.Random, language: str, *, held_out: bool) -> str:
    """One, two or three names, in the script of the language."""
    given = pools.split_pool(pools.GIVEN_NAMES, held_out=held_out)
    family = pools.split_pool(pools.FAMILY_NAMES, held_out=held_out)
    script = 1 if language == "UR" else 0
    roll = rng.random()
    if roll < SINGLE_NAME_SHARE:
        parts = [rng.choice(given)]
    elif roll < SINGLE_NAME_SHARE + THREE_NAMES_SHARE:
        parts = [rng.choice(given), rng.choice(given), rng.choice(family)]
    else:
        parts = [rng.choice(given), rng.choice(family)]
    return " ".join(part[script] for part in parts)


def email(rng: random.Random, _language: str, *, held_out: bool) -> str:
    """Built from a Latin name, on a reserved .test domain."""
    given = rng.choice(pools.split_pool(pools.GIVEN_NAMES, held_out=held_out))[0].lower()
    family = rng.choice(pools.split_pool(pools.FAMILY_NAMES, held_out=held_out))[0].lower()
    local = rng.choice((f"{given}.{family}", f"{given}_{family}{rng.randrange(10, 99)}", given))
    return f"{local}@{rng.choice(pools.EMAIL_DOMAINS)}"


def address(rng: random.Random, language: str) -> str:
    """House or flat, street, locality and city."""
    locality = rng.choice(pools.LOCALITIES)
    city = rng.choice(pools.CITIES)
    house, street = rng.randrange(1, 300), rng.randrange(1, 40)
    if language == "UR":
        return f"مکان نمبر {house}، گلی {street}، {locality[1]}، {city[1]}"
    if language == "ROMAN_UR":
        return f"Makan {house}, Gali {street}, {locality[0]}, {city[0]}"
    unit = rng.choice(("House", "Flat"))
    return f"{unit} {house}, Street {street}, {locality[0]}, {city[0]}"


def context(rng: random.Random, language: str) -> dict[str, str]:
    """Values that are never personal data: the model must learn to leave them alone."""
    script = 1 if language == "UR" else 0
    day, month, year = rng.randrange(1, 29), rng.randrange(1, 13), rng.randrange(2024, 2027)
    amount = rng.randrange(10_000, 900_000)
    return {
        "employer": rng.choice(pools.EMPLOYERS)[script],
        "designation": rng.choice(pools.DESIGNATIONS)[script],
        "month": rng.choice(pools.MONTHS)[script],
        "year": str(rng.randrange(2024, 2028)),
        "amount": f"{amount:,}" + (".00" if rng.random() < PAISA_SHARE else ""),
        "amount2": f"{rng.randrange(1_000, 90_000):,}",
        "date": f"{day:02d}/{month:02d}/{year}",
        "date2": f"{day:02d}/{month:02d}/{year + 1}",
        "ref": rng.choice((f"SAL-{year}-{month:02d}", f"REF{_digits(rng, 6)}")),
        "emp_no": f"{rng.choice(('ZTM', 'KCW', 'RSH'))}-{_digits(rng, 4)}",
    }


Generator = Callable[[random.Random, str], str]
FIXED_SHAPE: dict[str, Generator] = {
    "cnic": cnic,
    "ntn": ntn,
    "iban": iban,
    "phone": phone,
    "address": address,
}
