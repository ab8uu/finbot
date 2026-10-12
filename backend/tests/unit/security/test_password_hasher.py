from __future__ import annotations

import pytest

from finbot.security.password_hasher import BcryptPasswordHasher, PasswordTooLongError

FAST_ROUNDS = 4
PASSWORD = "Tangerine-Falcon-42"


@pytest.fixture
def hasher() -> BcryptPasswordHasher:
    return BcryptPasswordHasher(rounds=FAST_ROUNDS)


def test_hash_never_contains_the_plaintext(hasher: BcryptPasswordHasher) -> None:
    assert PASSWORD not in hasher.hash(PASSWORD)


def test_hash_is_salted_so_equal_passwords_hash_differently(hasher: BcryptPasswordHasher) -> None:
    assert hasher.hash(PASSWORD) != hasher.hash(PASSWORD)


def test_verify_accepts_the_original_password(hasher: BcryptPasswordHasher) -> None:
    password_hash = hasher.hash(PASSWORD)

    assert hasher.verify(PASSWORD, password_hash) is True


def test_verify_rejects_a_different_password(hasher: BcryptPasswordHasher) -> None:
    password_hash = hasher.hash(PASSWORD)

    assert hasher.verify("Tangerine-Falcon-43", password_hash) is False


def test_verify_treats_a_malformed_hash_as_mismatch(hasher: BcryptPasswordHasher) -> None:
    assert hasher.verify(PASSWORD, "not-a-bcrypt-hash") is False


def test_verify_treats_an_over_long_password_as_mismatch(hasher: BcryptPasswordHasher) -> None:
    password_hash = hasher.hash(PASSWORD)

    assert hasher.verify("x" * 73, password_hash) is False


def test_hash_refuses_password_over_72_bytes(hasher: BcryptPasswordHasher) -> None:
    with pytest.raises(PasswordTooLongError):
        hasher.hash("x" * 73)


def test_hash_records_the_configured_cost(hasher: BcryptPasswordHasher) -> None:
    assert hasher.hash(PASSWORD).startswith(f"$2b$0{FAST_ROUNDS}$")
