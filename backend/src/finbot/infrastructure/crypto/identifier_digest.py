from __future__ import annotations

import hashlib
import hmac

MIN_KEY_BYTES = 32


class HmacIdentifierProtector:
    def __init__(self, key: bytes) -> None:
        if len(key) < MIN_KEY_BYTES:
            raise ValueError(f"identifier key must be at least {MIN_KEY_BYTES} bytes")
        self._key = key

    def digest(self, kind: str, canonical_value: str) -> str:
        message = f"{kind}:{canonical_value}".encode()
        return hmac.new(self._key, message, hashlib.sha256).hexdigest()
