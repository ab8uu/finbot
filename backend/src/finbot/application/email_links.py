from __future__ import annotations

from dataclasses import dataclass

VERIFY_EMAIL_PATH = "/verify-email"
RESET_PASSWORD_PATH = "/reset-password"  # noqa: S105 - a URL path, not a password
SIGN_IN_PATH = "/login"


@dataclass(frozen=True, slots=True)
class EmailLinks:
    frontend_base_url: str

    def verify_email(self, raw_token: str) -> str:
        return f"{self._base}{VERIFY_EMAIL_PATH}#token={raw_token}"

    def reset_password(self, raw_token: str) -> str:
        return f"{self._base}{RESET_PASSWORD_PATH}#token={raw_token}"

    def sign_in(self) -> str:
        return f"{self._base}{SIGN_IN_PATH}"

    @property
    def _base(self) -> str:
        return self.frontend_base_url.rstrip("/")
