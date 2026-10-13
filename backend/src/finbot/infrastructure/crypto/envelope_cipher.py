"""AES-256-GCM envelope encryption (IDocumentCipher).

Every ciphertext - a wrapped key or encrypted content - is laid out as
``version (1 byte) || nonce (12 bytes) || AES-GCM output``. The version byte
leaves room to change algorithms later without guessing at old data. GCM's
associated data binds each ciphertext to its context (the document id), so
one document's bytes cannot be passed off as another's.
"""

from __future__ import annotations

import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from finbot.interfaces.document_cipher import CipherIntegrityError, DataKey

KEY_BYTES = 32
NONCE_BYTES = 12
FORMAT_VERSION = b"\x01"
_WRAP_CONTEXT = b"finbot:data-key:v1"
_HEADER_BYTES = len(FORMAT_VERSION) + NONCE_BYTES


class AesGcmEnvelopeCipher:
    """Data keys wrapped by one master key read from configuration."""

    def __init__(self, master_key: bytes) -> None:
        """The master key must be exactly 32 random bytes."""
        if len(master_key) != KEY_BYTES:
            raise ValueError(f"master key must be {KEY_BYTES} bytes")
        self._master = AESGCM(master_key)

    def new_data_key(self) -> DataKey:
        """A random 256-bit key, and the same key sealed under the master key."""
        plaintext = AESGCM.generate_key(bit_length=KEY_BYTES * 8)
        return DataKey(plaintext=plaintext, wrapped=_seal(self._master, plaintext, _WRAP_CONTEXT))

    def unwrap(self, wrapped: bytes) -> bytes:
        """The data key inside ``wrapped``."""
        return _open(self._master, wrapped, _WRAP_CONTEXT)

    def encrypt(self, key: bytes, plaintext: bytes, *, context: bytes) -> bytes:
        """Seal ``plaintext`` under a data key, bound to ``context``."""
        return _seal(AESGCM(key), plaintext, context)

    def decrypt(self, key: bytes, ciphertext: bytes, *, context: bytes) -> bytes:
        """Open a ciphertext made by ``encrypt`` with the same key and context."""
        return _open(AESGCM(key), ciphertext, context)


def _seal(cipher: AESGCM, plaintext: bytes, context: bytes) -> bytes:
    nonce = os.urandom(NONCE_BYTES)
    return FORMAT_VERSION + nonce + cipher.encrypt(nonce, plaintext, context)


def _open(cipher: AESGCM, sealed: bytes, context: bytes) -> bytes:
    if len(sealed) <= _HEADER_BYTES or sealed[:1] != FORMAT_VERSION:
        raise CipherIntegrityError("unrecognised ciphertext format")
    nonce = sealed[1:_HEADER_BYTES]
    try:
        return cipher.decrypt(nonce, sealed[_HEADER_BYTES:], context)
    except InvalidTag as error:
        raise CipherIntegrityError("ciphertext failed authentication") from error
