"""IClock backed by the system clock."""

from __future__ import annotations

from datetime import UTC, datetime


class SystemClock:
    """Real time, always timezone-aware UTC (brief section 7: timestamps stored UTC)."""

    def now(self) -> datetime:
        """Current instant."""
        return datetime.now(UTC)
