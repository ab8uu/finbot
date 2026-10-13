"""Identifiers digested, names encrypted, everything else plain."""

from __future__ import annotations

import os
from uuid import uuid4

import pytest

from finbot.domain.models.extracted_field import EncryptedText, PlainValue, ProtectedIdentifier
from finbot.domain.salary_certificate import FieldSpec, spec_for
from finbot.infrastructure.crypto.envelope_cipher import AesGcmEnvelopeCipher
from finbot.infrastructure.crypto.identifier_digest import HmacIdentifierProtector
from finbot.interfaces.document_cipher import CipherIntegrityError
from finbot.services.document_intelligence.field_protection import FieldProtector

TAX_YEAR = 2026
DOCUMENT = uuid4()


@pytest.fixture
def protector() -> FieldProtector:
    return FieldProtector(
        identifiers=HmacIdentifierProtector(b"k" * 32),
        cipher=AesGcmEnvelopeCipher(os.urandom(32)),
    )


def _spec(name: str) -> FieldSpec:
    spec = spec_for(name, TAX_YEAR)
    assert spec is not None
    return spec


KEY = os.urandom(32)


def test_an_identifier_keeps_only_a_digest_and_its_last_four(protector: FieldProtector) -> None:
    stored = protector.protect(
        _spec("employee_cnic"), "03520-7718492-5", data_key=KEY, document_id=DOCUMENT
    )

    assert isinstance(stored, ProtectedIdentifier)
    assert stored.last4 == "92-5"
    assert "7718492" not in stored.digest


def test_equal_identifiers_can_still_be_matched(protector: FieldProtector) -> None:
    first = protector.protect(
        _spec("employee_ntn"), "0718492-6", data_key=KEY, document_id=DOCUMENT
    )
    second = protector.protect(
        _spec("employee_ntn"), "0718492-6", data_key=KEY, document_id=uuid4()
    )

    assert first == second


def test_a_name_is_encrypted_and_readable_by_its_owner(protector: FieldProtector) -> None:
    stored = protector.protect(
        _spec("employee_name"), "Areeb Nawaz Khokhar", data_key=KEY, document_id=DOCUMENT
    )

    assert isinstance(stored, EncryptedText)
    assert b"Areeb" not in stored.ciphertext
    assert protector.reveal("employee_name", stored, data_key=KEY, document_id=DOCUMENT) == (
        "Areeb Nawaz Khokhar"
    )


def test_an_encrypted_name_cannot_be_moved_to_another_document(protector: FieldProtector) -> None:
    stored = protector.protect(
        _spec("employee_name"), "Areeb Nawaz Khokhar", data_key=KEY, document_id=DOCUMENT
    )

    with pytest.raises(CipherIntegrityError):
        protector.reveal("employee_name", stored, data_key=KEY, document_id=uuid4())


def test_amounts_stay_plain(protector: FieldProtector) -> None:
    stored = protector.protect(
        _spec("total_tax_deducted"), "466000.00", data_key=KEY, document_id=DOCUMENT
    )

    assert stored == PlainValue("466000.00")
    assert protector.reveal("total_tax_deducted", stored, data_key=None, document_id=DOCUMENT) == (
        "466000.00"
    )


def test_identifiers_are_never_revealed(protector: FieldProtector) -> None:
    stored = ProtectedIdentifier("a" * 64, "92-5")

    assert protector.reveal("employee_cnic", stored, data_key=KEY, document_id=DOCUMENT) is None


def test_without_the_key_a_name_stays_hidden(protector: FieldProtector) -> None:
    stored = protector.protect(
        _spec("employee_name"), "Areeb Nawaz Khokhar", data_key=KEY, document_id=DOCUMENT
    )

    assert protector.reveal("employee_name", stored, data_key=None, document_id=DOCUMENT) is None
