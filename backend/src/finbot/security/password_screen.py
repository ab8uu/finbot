"""Password screening: guessability (zxcvbn) and known breaches (Pwned Passwords).

* **Guessability.** zxcvbn estimates how many guesses an attacker needs,
  recognising dictionary words, names, keyboard runs, dates, repeats and
  l33t substitutions - and the user's own email and name. A password must
  need at least 10^10 guesses (zxcvbn's "very unguessable" level, chosen for
  financial data). Two common words joined by one symbol ("hello@world",
  about 10^8) do not reach it: cracking tools combine dictionary words and
  separators, and at 10^8 a stolen bcrypt hash could fall in hours on a GPU.
  At 10^10 it would take months. Any route gets there: a random 10-character
  mix, a memorable password with more to it ("Lahore@2024!"), or three or
  more words ("my sunflower garden"). Guessable choices fail however they are
  dressed up: "Password1234!", "qwerty12345", "Islamabad1947". No composition
  rules (an uppercase, a digit, a symbol): NIST SP 800-63B advises against them.
* **Breaches.** Pwned Passwords is queried with k-anonymity: only the first
  five characters of the password's SHA-1 leave the server, never the
  password or its full hash. If the service cannot be reached the check is
  skipped (logged): an outage must not stop people registering.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

import httpx
import structlog
from zxcvbn import zxcvbn

from finbot.domain.password_policy import MAX_PASSWORD_BYTES, PasswordViolation

# At least ten billion guesses (log10), whatever the password looks like.
MIN_GUESSES_LOG10 = 10.0
PWNED_RANGE_URL = "https://api.pwnedpasswords.com/range/"
PWNED_TIMEOUT_SECONDS = 3.0
# zxcvbn's cost grows with length; nothing past bcrypt's limit is stored anyway.
_SCORED_CHARACTERS = MAX_PASSWORD_BYTES
# Words this short are too common to count as personal.
MIN_INPUT_WORD = 3

_logger = structlog.get_logger(__name__)


class PasswordScreen:
    """``check_breaches`` is off in tests and offline development."""

    def __init__(self, *, check_breaches: bool, client: httpx.AsyncClient | None = None) -> None:
        """The HTTP client is injectable so tests never reach the network."""
        self._check_breaches = check_breaches
        self._client = client

    async def screen(self, password: str, *, user_inputs: Sequence[str]) -> list[str]:
        """Too guessable and/or seen in a breach; empty when it passes both."""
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
    """An email or a name, and the words in it, so each counts as a known input."""
    words = [
        w for w in value.replace("@", " ").replace(".", " ").split() if len(w) >= MIN_INPUT_WORD
    ]
    return [value, *words]
