"""Contract for screening a new password beyond the fixed rules of the domain policy.

The domain policy (``domain.password_policy``) holds what needs no outside
knowledge: length, a short blocklist, the user's own email or name. A screen
adds what does: an estimate of how guessable the password is, and whether it
has appeared in a known data breach (NIST SP 800-63B 3.1.1.2, OWASP ASVS 2.1.7).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol


class IPasswordScreen(Protocol):
    """Reasons a password is refused, as ``PasswordViolation`` values; empty if none."""

    async def screen(self, password: str, *, user_inputs: Sequence[str]) -> list[str]:
        """``user_inputs`` (email, name) make passwords built from them score as weak."""
        ...
