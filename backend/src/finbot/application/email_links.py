"""Frontend links placed in transactional email.

Tokens travel in the URL *fragment* (after ``#``). Browsers never send the
fragment to a server, so the secret cannot appear in access logs, proxy logs
or a ``Referer`` header - the frontend reads it and posts it in a request body.
"""

from __future__ import annotations

from dataclasses import dataclass

VERIFY_EMAIL_PATH = "/verify-email"
RESET_PASSWORD_PATH = "/reset-password"  # noqa: S105 - a URL path, not a password
SIGN_IN_PATH = "/login"


@dataclass(frozen=True, slots=True)
class EmailLinks:
    """Builds absolute frontend URLs from the configured base."""

    frontend_base_url: str

    def verify_email(self, raw_token: str) -> str:
        """Link that confirms an address (UC-01, UC-03 email change)."""
        return f"{self._base}{VERIFY_EMAIL_PATH}#token={raw_token}"

    def reset_password(self, raw_token: str) -> str:
        """Link that sets a new password (UC-02 A1.2)."""
        return f"{self._base}{RESET_PASSWORD_PATH}#token={raw_token}"

    def sign_in(self) -> str:
        """Plain sign-in link for notices that carry no secret."""
        return f"{self._base}{SIGN_IN_PATH}"

    @property
    def _base(self) -> str:
        return self.frontend_base_url.rstrip("/")
