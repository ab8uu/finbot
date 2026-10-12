"""Email normalisation, applied before every comparison and every write.

Addresses are trimmed and lower-cased so ``Areeb@Example.test`` and
``areeb@example.test`` are one account - the database enforces the same rule
with a CHECK constraint, so nothing can bypass it.
"""

from __future__ import annotations


def normalize_email(email: str) -> str:
    """Canonical stored form of an email address."""
    return email.strip().lower()
