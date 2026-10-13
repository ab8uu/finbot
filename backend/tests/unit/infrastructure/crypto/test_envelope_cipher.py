"""Envelope encryption: confidentiality, integrity and binding to the document."""

from __future__ import annotations

import os

import pytest

from finbot.infrastructure.crypto.envelope_cipher import AesGcmEnvelopeCipher
from finbot.interfaces.document_cipher import CipherIntegrityError

CONTEXT = b"document-1"
SECRET = b"CNIC 03520-7718492-5 salary 3,600,000"


@pytest.fixture
def cipher() -> AesGcmEnvelopeCipher:
    return AesGcmEnvelopeCipher(os.urandom(32))


def test_content_round_trips(cipher: AesGcmEnvelopeCipher) -> None:
    key = cipher.new_data_key()

    sealed = cipher.encrypt(key.plaintext, SECRET, context=CONTEXT)

    assert cipher.decrypt(key.plaintext, sealed, context=CONTEXT) == SECRET


def test_ciphertext_does_not_contain_the_plaintext(cipher: AesGcmEnvelopeCipher) -> None:
    key = cipher.new_data_key()

    assert b"03520" not in cipher.encrypt(key.plaintext, SECRET, context=CONTEXT)


def test_a_wrapped_key_unwraps_to_the_data_key(cipher: AesGcmEnvelopeCipher) -> None:
    key = cipher.new_data_key()

    assert cipher.unwrap(key.wrapped) == key.plaintext


def test_a_wrapped_key_does_not_contain_the_data_key(cipher: AesGcmEnvelopeCipher) -> None:
    key = cipher.new_data_key()

    assert key.plaintext not in key.wrapped


def test_every_data_key_is_different(cipher: AesGcmEnvelopeCipher) -> None:
    assert cipher.new_data_key().plaintext != cipher.new_data_key().plaintext


def test_encrypting_twice_gives_different_ciphertexts(cipher: AesGcmEnvelopeCipher) -> None:
    key = cipher.new_data_key().plaintext

    first = cipher.encrypt(key, SECRET, context=CONTEXT)
    second = cipher.encrypt(key, SECRET, context=CONTEXT)

    assert first != second


def test_a_ciphertext_is_bound_to_its_document(cipher: AesGcmEnvelopeCipher) -> None:
    key = cipher.new_data_key().plaintext
    sealed = cipher.encrypt(key, SECRET, context=CONTEXT)

    with pytest.raises(CipherIntegrityError):
        cipher.decrypt(key, sealed, context=b"document-2")


def test_tampering_is_detected(cipher: AesGcmEnvelopeCipher) -> None:
    key = cipher.new_data_key().plaintext
    sealed = bytearray(cipher.encrypt(key, SECRET, context=CONTEXT))
    sealed[-1] ^= 0x01

    with pytest.raises(CipherIntegrityError):
        cipher.decrypt(key, bytes(sealed), context=CONTEXT)


@pytest.mark.parametrize("garbage", [b"", b"\x01" + b"\x00" * 12, b"\x02" + b"\x00" * 40])
def test_malformed_ciphertext_is_refused(cipher: AesGcmEnvelopeCipher, garbage: bytes) -> None:
    with pytest.raises(CipherIntegrityError):
        cipher.decrypt(os.urandom(32), garbage, context=CONTEXT)


def test_another_master_key_cannot_unwrap(cipher: AesGcmEnvelopeCipher) -> None:
    wrapped = cipher.new_data_key().wrapped

    with pytest.raises(CipherIntegrityError):
        AesGcmEnvelopeCipher(os.urandom(32)).unwrap(wrapped)


def test_a_short_master_key_is_refused() -> None:
    with pytest.raises(ValueError, match="32 bytes"):
        AesGcmEnvelopeCipher(b"too short")
