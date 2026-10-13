"""Contract for envelope encryption of documents at rest (brief section 3.1).

Each document gets its own data key. The data key encrypts the document's
bytes (and its encrypted fields); the data key itself is stored only in
wrapped form, encrypted by a master key held in configuration. Destroying a
document's wrapped key makes everything encrypted under it unrecoverable.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class CipherIntegrityError(Exception):
    """Ciphertext failed authentication: tampered, truncated or bound to another document."""


@dataclass(frozen=True, slots=True)
class DataKey:
    """A fresh data key: use ``plaintext`` now, store only ``wrapped``."""

    plaintext: bytes
    wrapped: bytes


class IDocumentCipher(Protocol):
    """Authenticated encryption bound to a context, normally the document id."""

    def new_data_key(self) -> DataKey:
        """Generate a random data key and its wrapped form."""
        ...

    def unwrap(self, wrapped: bytes) -> bytes:
        """Recover a data key from its wrapped form."""
        ...

    def encrypt(self, key: bytes, plaintext: bytes, *, context: bytes) -> bytes:
        """Encrypt; decryption succeeds only with the same key and context."""
        ...

    def decrypt(self, key: bytes, ciphertext: bytes, *, context: bytes) -> bytes:
        """Decrypt, or raise ``CipherIntegrityError``."""
        ...
