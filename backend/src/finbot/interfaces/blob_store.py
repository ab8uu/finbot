"""Contract for storing opaque bytes by reference.

The store only ever sees ciphertext; encryption happens before ``put``. A
filesystem volume implements it now; object storage can replace it without
any caller changing.
"""

from __future__ import annotations

from typing import Protocol


class BlobNotFoundError(Exception):
    """Nothing is stored under the reference."""


class IBlobStore(Protocol):
    """Write-once blobs addressed by a reference the caller chooses."""

    async def put(self, ref: str, data: bytes) -> None:
        """Store ``data`` under ``ref``, replacing anything there."""
        ...

    async def get(self, ref: str) -> bytes:
        """The bytes under ``ref``, or ``BlobNotFoundError``."""
        ...

    async def delete(self, ref: str) -> None:
        """Remove ``ref``; deleting something already gone is not an error."""
        ...
