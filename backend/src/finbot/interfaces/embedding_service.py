"""Contract for turning text into vectors (brief section 8, UC-08 step 6).

Only masked text is ever passed in: the semantic matcher receives narrations
after the PII masker has run, so even a hosted implementation would never
see an identifier. An unavailable service is reported, not hidden, so the
run can fall back to exact and fuzzy matching and say so (UC-08 E2.6).
"""

from __future__ import annotations

from typing import Protocol

Vector = tuple[float, ...]


class EmbeddingUnavailableError(Exception):
    """The embedding model cannot be reached or loaded right now."""


class IEmbeddingService(Protocol):
    """Unit-length vectors, so a dot product is the cosine similarity."""

    async def embed(self, texts: list[str]) -> list[Vector]:
        """One vector per text, in order, or raise ``EmbeddingUnavailableError``."""
        ...
