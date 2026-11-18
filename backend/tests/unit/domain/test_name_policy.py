"""Full names: letters in any script, with the few joiners real names use."""

from __future__ import annotations

import pytest

from finbot.domain.name_policy import find_name_violations, normalize_full_name

ACCEPTED = [
    "Areeb Nawaz Khokhar",
    "Ali",
    "عریب نواز کھوکھر",
    "مُحَمَّد علی",
    "José Müller",
    "Zoë O'Brien-Smith",
    "D" + chr(0x2019) + "Souza",
    "Muhammad Ali Jr.",
    "Dr. Sana Iqbal",
    "李小龍",
    "Ng",
]

REFUSED = {
    "Ali123": ["name_has_digits"],
    "123": ["name_has_digits", "name_too_few_letters"],
    "Ali Khan 2": ["name_has_digits"],
    "Ali ٣": ["name_has_digits"],
    "۱۲۳ علی": ["name_has_digits"],
    "Ali@Khan": ["name_has_symbols"],
    "Ali_Khan": ["name_has_symbols"],
    "<script>alert(1)</script>": ["name_has_digits", "name_has_symbols"],
    "Robert'); DROP TABLE users;--": ["name_has_symbols"],
    "Ali 😀": ["name_has_symbols"],
    "Ali\u200bKhan": ["name_has_symbols"],
    "Ali\tKhan!": ["name_has_symbols"],
    "-Ali": ["name_has_symbols"],
    "'Ali": ["name_has_symbols"],
    "Ali--Khan": ["name_has_symbols"],
    "Ali..": ["name_has_symbols"],
    "Ali - Khan": ["name_has_symbols"],
    "$$$": ["name_has_symbols", "name_too_few_letters"],
    "---": ["name_has_symbols", "name_too_few_letters"],
    "A": ["name_too_few_letters"],
    "A.": ["name_too_few_letters"],
}


@pytest.mark.parametrize("name", ACCEPTED)
def test_real_names_in_any_script_are_accepted(name: str) -> None:
    assert find_name_violations(normalize_full_name(name)) == []


@pytest.mark.parametrize(("name", "expected"), REFUSED.items())
def test_digits_symbols_and_bare_punctuation_are_refused(name: str, expected: list[str]) -> None:
    assert [v.value for v in find_name_violations(normalize_full_name(name))] == expected


def test_spacing_is_tidied() -> None:
    assert normalize_full_name("  Areeb \t  Khokhar \n") == "Areeb Khokhar"
    assert normalize_full_name("") == ""
