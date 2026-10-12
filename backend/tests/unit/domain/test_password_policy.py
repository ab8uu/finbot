from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from finbot.domain.password_policy import (
    MAX_PASSWORD_BYTES,
    MIN_PASSWORD_CHARACTERS,
    PasswordViolation,
    find_password_violations,
)

EMAIL = "areeb.khokhar@example.test"
GOOD_PASSWORD = "Tangerine-Falcon-42"


def test_strong_password_has_no_violations() -> None:
    assert find_password_violations(GOOD_PASSWORD, EMAIL) == []


def test_password_one_below_minimum_is_too_short() -> None:
    password = "Zq7!" + "x" * (MIN_PASSWORD_CHARACTERS - 5)

    assert PasswordViolation.TOO_SHORT in find_password_violations(password, EMAIL)


def test_password_at_minimum_is_not_too_short() -> None:
    password = "Zq7!" + "x" * (MIN_PASSWORD_CHARACTERS - 4)

    assert PasswordViolation.TOO_SHORT not in find_password_violations(password, EMAIL)


def test_password_at_byte_limit_is_accepted() -> None:
    password = "Zq7!" + "y" * (MAX_PASSWORD_BYTES - 4)

    assert PasswordViolation.TOO_LONG not in find_password_violations(password, EMAIL)


def test_password_one_byte_over_limit_is_too_long() -> None:
    password = "Zq7!" + "y" * (MAX_PASSWORD_BYTES - 3)

    assert PasswordViolation.TOO_LONG in find_password_violations(password, EMAIL)


def test_multibyte_password_is_measured_in_bytes_not_characters() -> None:
    password = "ٹ" * 40  # 40 characters, 80 UTF-8 bytes

    assert PasswordViolation.TOO_LONG in find_password_violations(password, EMAIL)


def test_common_password_is_rejected_case_insensitively() -> None:
    assert PasswordViolation.TOO_COMMON in find_password_violations("Pakistan1234", EMAIL)


def test_password_containing_email_local_part_is_rejected() -> None:
    password = "areeb.khokhar-2026!"

    assert PasswordViolation.CONTAINS_EMAIL in find_password_violations(password, EMAIL)


def test_single_repeated_character_is_rejected() -> None:
    password = "a" * MIN_PASSWORD_CHARACTERS

    assert PasswordViolation.SINGLE_REPEATED_CHARACTER in find_password_violations(password, EMAIL)


@given(st.text(min_size=0, max_size=MIN_PASSWORD_CHARACTERS - 1))
def test_any_password_shorter_than_minimum_is_too_short(password: str) -> None:
    assert PasswordViolation.TOO_SHORT in find_password_violations(password, EMAIL)


@given(st.text(min_size=1, max_size=200))
def test_too_long_flag_matches_utf8_byte_length(password: str) -> None:
    too_long = PasswordViolation.TOO_LONG in find_password_violations(password, EMAIL)

    assert too_long is (len(password.encode("utf-8")) > MAX_PASSWORD_BYTES)


@given(st.text(max_size=100))
def test_policy_is_deterministic(password: str) -> None:
    assert find_password_violations(password, EMAIL) == find_password_violations(password, EMAIL)
