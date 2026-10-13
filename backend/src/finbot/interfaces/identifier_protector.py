"""Contract for holding identifiers so they can be matched but not read.

Brief section 8: a CNIC, NTN or account number is stored as a keyed hash of
its canonical form, which makes equal identifiers compare equal (exact
reconciliation still works) without the database ever holding the number.
"""

from __future__ import annotations

from typing import Protocol


class IIdentifierProtector(Protocol):
    """Keyed, one-way digests of canonical identifier values."""

    def digest(self, kind: str, canonical_value: str) -> str:
        """A hex digest; equal for equal (kind, value) pairs and not reversible."""
        ...
