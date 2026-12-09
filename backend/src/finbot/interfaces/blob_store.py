from __future__ import annotations

from typing import Protocol


class BlobNotFoundError(Exception): ...


class IBlobStore(Protocol):
    async def put(self, ref: str, data: bytes) -> None: ...

    async def get(self, ref: str) -> bytes: ...

    async def delete(self, ref: str) -> None: ...
