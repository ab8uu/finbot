from __future__ import annotations

from typing import Protocol

Vector = tuple[float, ...]


class EmbeddingUnavailableError(Exception): ...


class IEmbeddingService(Protocol):
    async def embed(self, texts: list[str]) -> list[Vector]: ...
