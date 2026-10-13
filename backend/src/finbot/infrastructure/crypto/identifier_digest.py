"""HMAC-SHA256 digests of identifiers (IIdentifierProtector).

The kind is part of the message, so a CNIC and an NTN that happened to share
digits would still digest differently. Without the key, a digest cannot be
reversed or brute-forced from the small space of valid CNICs, which a plain
unkeyed hash could be.
"""

from __future__ import annotations

import hashlib
import hmac

MIN_KEY_BYTES = 32


class HmacIdentifierProtector:
    """Keyed digests with a server-side key from configuration."""

    def __init__(self, key: bytes) -> None:
        """A short key would make the digests guessable, so it is refused."""
        if len(key) < MIN_KEY_BYTES:
            raise ValueError(f"identifier key must be at least {MIN_KEY_BYTES} bytes")
        self._key = key

    def digest(self, kind: str, canonical_value: str) -> str:
        """Hex HMAC of ``kind:value``."""
        message = f"{kind}:{canonical_value}".encode()
        return hmac.new(self._key, message, hashlib.sha256).hexdigest()
