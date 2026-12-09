from __future__ import annotations

import hashlib
from collections.abc import Sequence

import httpx
import structlog
from zxcvbn import zxcvbn

from finbot.domain.password_policy import MAX_PASSWORD_BYTES, PasswordViolation

MIN_GUESSES_LOG10 = 10.0
PWNED_RANGE_URL = "https://api.pwnedpasswords.com/range/"
PWNED_TIMEOUT_SECONDS = 3.0
_SCORED_CHARACTERS = MAX_PASSWORD_BYTES
MIN_INPUT_WORD = 3

_logger = structlog.get_logger(__name__)


class PasswordScreen:
    def __init__(self, *, check_breaches: bool, client: httpx.AsyncClient | None = None) -> None:
        self._check_breaches = check_breaches
        self._client = client

    async def screen(self, password: str, *, user_inputs: Sequence[str]) -> list[str]:
        problems: list[str] = []
        inputs = [part for value in user_inputs for part in _parts(value)]
        result = zxcvbn(password[:_SCORED_CHARACTERS], user_inputs=inputs)
        guesses_log10: float = result["guesses_log10"]
        if guesses_log10 < MIN_GUESSES_LOG10:
            problems.append(PasswordViolation.TOO_WEAK.value)
        if self._check_breaches and await self._breached(password):
            problems.append(PasswordViolation.BREACHED.value)
        return problems

    async def _breached(self, password: str) -> bool:
        digest = hashlib.sha1(password.encode("utf-8"), usedforsecurity=False).hexdigest().upper()
        prefix, suffix = digest[:5], digest[5:]
        try:
            client = self._client or httpx.AsyncClient(timeout=PWNED_TIMEOUT_SECONDS)
            try:
                response = await client.get(
                    PWNED_RANGE_URL + prefix, headers={"Add-Padding": "true"}
                )
                response.raise_for_status()
            finally:
                if self._client is None:
                    await client.aclose()
        except httpx.HTTPError as error:
            _logger.warning("password_breach_check_unavailable", reason=type(error).__name__)
            return False
        for line in response.text.splitlines():
            found, _, count = line.partition(":")
            if found.strip() == suffix and count.strip() not in {"", "0"}:
                return True
        return False


def _parts(value: str) -> list[str]:
    words = [
        w for w in value.replace("@", " ").replace(".", " ").split() if len(w) >= MIN_INPUT_WORD
    ]
    return [value, *words]
