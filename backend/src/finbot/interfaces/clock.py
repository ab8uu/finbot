"""Time as a dependency, so every expiry and lockout rule is testable to the second."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol


class IClock(Protocol):
    """Source of the current instant."""

    def now(self) -> datetime:
        """Current time, timezone-aware, in UTC."""
        ...
