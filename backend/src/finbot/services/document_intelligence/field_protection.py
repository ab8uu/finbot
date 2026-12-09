from __future__ import annotations

from uuid import UUID

from finbot.domain.enums import FieldProtection
from finbot.domain.field_values import last_four
from finbot.domain.models.extracted_field import (
    EncryptedText,
    PlainValue,
    ProtectedIdentifier,
    StoredValue,
)
from finbot.domain.salary_certificate import FieldSpec
from finbot.interfaces.document_cipher import IDocumentCipher
from finbot.interfaces.identifier_protector import IIdentifierProtector


class FieldProtector:
    def __init__(self, *, identifiers: IIdentifierProtector, cipher: IDocumentCipher) -> None:
        self._identifiers = identifiers
        self._cipher = cipher

    def protect(
        self, spec: FieldSpec, canonical: str, *, data_key: bytes, document_id: UUID
    ) -> StoredValue:
        match spec.protection:
            case FieldProtection.IDENTIFIER:
                return ProtectedIdentifier(
                    digest=self._identifiers.digest(spec.kind.value, canonical),
                    last4=last_four(canonical),
                )
            case FieldProtection.ENCRYPTED:
                return EncryptedText(
                    self._cipher.encrypt(
                        data_key, canonical.encode(), context=_context(document_id, spec.name)
                    )
                )
            case FieldProtection.PLAIN:
                return PlainValue(canonical)

    def reveal(
        self, field_name: str, value: StoredValue, *, data_key: bytes | None, document_id: UUID
    ) -> str | None:
        match value:
            case PlainValue(text=text):
                return text
            case EncryptedText(ciphertext=ciphertext) if data_key is not None:
                return self._cipher.decrypt(
                    data_key, ciphertext, context=_context(document_id, field_name)
                ).decode()
            case _:
                return None


def _context(document_id: UUID, field_name: str) -> bytes:
    return f"{document_id}:{field_name}".encode()
