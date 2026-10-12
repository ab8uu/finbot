"""Domain exception hierarchy.

Every exception FinBot raises deliberately derives from ``FinBotError`` and
carries a stable machine-readable ``code``. The gateway maps that code to an
RFC 7807 problem response, so clients branch on the code and never on message
text, which is free to change.
"""

from __future__ import annotations


class FinBotError(Exception):
    """Base class for every deliberate FinBot failure."""

    code: str = "finbot.error"
    http_status: int = 500

    def __init__(self, message: str) -> None:
        """Keep the message for logs; clients see only the code and a safe title."""
        super().__init__(message)
        self.message = message


class ServiceUnavailableError(FinBotError):
    """A backing store is unreachable (UC-01 E2.4, UC-02 E2.3, UC-03 E3.5)."""

    code = "service.unavailable"
    http_status = 503
