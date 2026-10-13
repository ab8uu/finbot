"""Identifier digests: equal for equal values, unreadable, keyed."""

from __future__ import annotations

import pytest

from finbot.infrastructure.crypto.identifier_digest import HmacIdentifierProtector

KEY = b"k" * 32
CNIC = "03520-7718492-5"


def test_equal_identifiers_digest_equal() -> None:
    protector = HmacIdentifierProtector(KEY)

    assert protector.digest("CNIC", CNIC) == protector.digest("CNIC", CNIC)


def test_the_digest_does_not_reveal_the_value() -> None:
    digest = HmacIdentifierProtector(KEY).digest("CNIC", CNIC)

    assert "7718492" not in digest
    assert len(digest) == 64


def test_the_kind_separates_digests() -> None:
    protector = HmacIdentifierProtector(KEY)

    assert protector.digest("CNIC", "07184926") != protector.digest("NTN", "07184926")


def test_another_key_gives_another_digest() -> None:
    first = HmacIdentifierProtector(KEY).digest("CNIC", CNIC)

    assert HmacIdentifierProtector(b"x" * 32).digest("CNIC", CNIC) != first


def test_a_short_key_is_refused() -> None:
    with pytest.raises(ValueError, match="32 bytes"):
        HmacIdentifierProtector(b"short")
