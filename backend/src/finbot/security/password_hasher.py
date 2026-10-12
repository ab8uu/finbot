"""bcrypt password hashing, called directly (see docs/decisions.md for why not passlib).

bcrypt salts every hash and embeds the salt and cost in the result, so a stored
hash is self-describing and the cost can be raised later without breaking
existing logins. The 72-byte input limit is enforced here as well as in the
password policy, because silently hashing a truncated password is worse than
refusing it.
"""

from __future__ import annotations

import bcrypt

from finbot.domain.password_policy import MAX_PASSWORD_BYTES

DEFAULT_BCRYPT_ROUNDS = 12
_ENCODING = "utf-8"


class PasswordTooLongError(ValueError):
    """Raised instead of letting bcrypt truncate or reject the input on its own terms."""


class BcryptPasswordHasher:
    """IPasswordHasher implementation. ``rounds`` is the log2 work factor."""

    def __init__(self, rounds: int = DEFAULT_BCRYPT_ROUNDS) -> None:
        """Tests pass a low cost for speed; production uses the default."""
        self._rounds = rounds

    def hash(self, password: str) -> str:
        """Salt and hash a password."""
        encoded = _encode(password)
        return bcrypt.hashpw(encoded, bcrypt.gensalt(rounds=self._rounds)).decode(_ENCODING)

    def verify(self, password: str, password_hash: str) -> bool:
        """Constant-time check; any malformed input is simply a mismatch."""
        try:
            return bcrypt.checkpw(_encode(password), password_hash.encode(_ENCODING))
        except (PasswordTooLongError, ValueError):
            return False


def _encode(password: str) -> bytes:
    encoded = password.encode(_ENCODING)
    if len(encoded) > MAX_PASSWORD_BYTES:
        raise PasswordTooLongError(f"password exceeds {MAX_PASSWORD_BYTES} bytes")
    return encoded
