from __future__ import annotations

from enum import StrEnum

MIN_PASSWORD_CHARACTERS = 8
MAX_PASSWORD_BYTES = 72
MIN_NAME_PART = 4

_COMMON_PASSWORDS = frozenset(
    {
        "password1234",
        "password12",
        "password123",
        "1234567890",
        "qwerty1234",
        "qwertyuiop",
        "pakistan12",
        "pakistan123",
        "iloveyou12",
        "passwordpassword",
        "123456789012",
        "qwertyuiopas",
        "iloveyou1234",
        "pakistan1234",
        "pakistanzindabad",
        "letmein12345",
        "welcome12345",
        "adminadmin12",
        "finbotfinbot",
        "abcdefghijkl",
    }
)


class PasswordViolation(StrEnum):
    TOO_SHORT = "too_short"
    TOO_LONG = "too_long"
    TOO_COMMON = "too_common"
    CONTAINS_EMAIL = "contains_email"
    SINGLE_REPEATED_CHARACTER = "single_repeated_character"
    CONTAINS_NAME = "contains_name"
    TOO_WEAK = "too_weak"
    BREACHED = "breached"


def find_password_violations(
    password: str, email: str, full_name: str = ""
) -> list[PasswordViolation]:
    violations: list[PasswordViolation] = []
    if len(password) < MIN_PASSWORD_CHARACTERS:
        violations.append(PasswordViolation.TOO_SHORT)
    if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        violations.append(PasswordViolation.TOO_LONG)
    if password.lower() in _COMMON_PASSWORDS:
        violations.append(PasswordViolation.TOO_COMMON)
    local_part = email.split("@", 1)[0].lower()
    if local_part and local_part in password.lower():
        violations.append(PasswordViolation.CONTAINS_EMAIL)
    lowered = password.lower()
    if any(len(word) >= MIN_NAME_PART and word in lowered for word in full_name.lower().split()):
        violations.append(PasswordViolation.CONTAINS_NAME)
    if password and len(set(password)) == 1:
        violations.append(PasswordViolation.SINGLE_REPEATED_CHARACTER)
    return violations
