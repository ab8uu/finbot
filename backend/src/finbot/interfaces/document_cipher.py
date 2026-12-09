from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class CipherIntegrityError(Exception): ...


@dataclass(frozen=True, slots=True)
class DataKey:
    plaintext: bytes
    wrapped: bytes


class IDocumentCipher(Protocol):
    def new_data_key(self) -> DataKey: ...

    def unwrap(self, wrapped: bytes) -> bytes: ...

    def encrypt(self, key: bytes, plaintext: bytes, *, context: bytes) -> bytes: ...

    def decrypt(self, key: bytes, ciphertext: bytes, *, context: bytes) -> bytes: ...
