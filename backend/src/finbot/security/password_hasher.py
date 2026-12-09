from __future__ import annotations

import bcrypt

from finbot.domain.password_policy import MAX_PASSWORD_BYTES

DEFAULT_BCRYPT_ROUNDS = 12
_ENCODING = "utf-8"


class PasswordTooLongError(ValueError): ...


class BcryptPasswordHasher:
    def __init__(self, rounds: int = DEFAULT_BCRYPT_ROUNDS) -> None:
        self._rounds = rounds

    def hash(self, password: str) -> str:
        encoded = _encode(password)
        return bcrypt.hashpw(encoded, bcrypt.gensalt(rounds=self._rounds)).decode(_ENCODING)

    def verify(self, password: str, password_hash: str) -> bool:
        try:
            return bcrypt.checkpw(_encode(password), password_hash.encode(_ENCODING))
        except (PasswordTooLongError, ValueError):
            return False


def _encode(password: str) -> bytes:
    encoded = password.encode(_ENCODING)
    if len(encoded) > MAX_PASSWORD_BYTES:
        raise PasswordTooLongError(f"password exceeds {MAX_PASSWORD_BYTES} bytes")
    return encoded
