"""Password strength policy (UC-01 E1.3).

Follows NIST SP 800-63B and OWASP ASVS 2.1 rather than composition rules:
at least 8 characters (as Google accounts require), any characters allowed
(spaces and Unicode included), a blocklist of common passwords, and no
reuse of the account's own email or name. What needs outside knowledge - how guessable the password is, and
whether it appeared in a data breach - is screened by ``IPasswordScreen``.
The 72-byte ceiling is bcrypt's hard limit - beyond it bcrypt either errors or
silently ignores the tail, and a password the user believes is long would not be.
"""

from __future__ import annotations

from enum import StrEnum

MIN_PASSWORD_CHARACTERS = 8
MAX_PASSWORD_BYTES = 72
# Shorter parts of a name ("Ali" is common inside words) are not refused.
MIN_NAME_PART = 4

# Common choices that satisfy the length rule; a deliberately small, readable list.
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
    """Why a password was refused; returned to the client as field-level reasons."""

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
    """Every rule the password breaks; an empty list means it is acceptable."""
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
