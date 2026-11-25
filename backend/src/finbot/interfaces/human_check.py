"""Telling people from bots at sign-up and sign-in (Google reCAPTCHA)."""

from __future__ import annotations

from typing import Protocol


class IHumanCheck(Protocol):
    """Checks the token the browser got from the "I'm not a robot" box."""

    @property
    def enabled(self) -> bool:
        """Whether a token is required at all."""
        ...

    async def passed(self, token: str | None, client_ip: str | None) -> bool:
        """True when the token proves a person ticked the box just now."""
        ...


class NoHumanCheck:
    """No check configured (development and tests): every request passes."""

    enabled = False

    async def passed(self, token: str | None, client_ip: str | None) -> bool:
        """Always passes."""
        del token, client_ip
        return True
