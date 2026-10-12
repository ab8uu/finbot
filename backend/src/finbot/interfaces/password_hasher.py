"""Password hashing contract. Implementations must salt per password (NFR-DAT-02)."""

from __future__ import annotations

from typing import Protocol


class IPasswordHasher(Protocol):
    """One-way, salted password hashing."""

    def hash(self, password: str) -> str:
        """Return a self-describing hash (algorithm, cost and salt included)."""
        ...

    def verify(self, password: str, password_hash: str) -> bool:
        """True if ``password`` produced ``password_hash``; never raises on a mismatch."""
        ...
