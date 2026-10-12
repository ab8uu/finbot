"""Contract for throttling repeated attempts (UC-02 qualities: rate limiting)."""

from __future__ import annotations

from typing import Protocol


class IRateLimiter(Protocol):
    """Fixed-window counter keyed by an opaque string (route plus client address)."""

    async def allow(self, key: str, *, limit: int, window_seconds: int) -> bool:
        """Count one attempt; False once ``limit`` attempts fall in the current window."""
        ...
