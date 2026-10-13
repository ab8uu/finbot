"""Turning canonical values into what may be stored, and back for display.

Brief section 8: identifiers are kept as a keyed digest plus the last four
characters (so exact matching still works), names are encrypted with the
document's data key (so fuzzy matching can decrypt them in-process), and
everything else is stored as plain text. A name's ciphertext is bound to its
document and field, so it cannot be moved onto another record.
"""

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
    """Applies the protection each field's kind requires."""

    def __init__(self, *, identifiers: IIdentifierProtector, cipher: IDocumentCipher) -> None:
        """Keys live inside the injected implementations, never here."""
        self._identifiers = identifiers
        self._cipher = cipher

    def protect(
        self, spec: FieldSpec, canonical: str, *, data_key: bytes, document_id: UUID
    ) -> StoredValue:
        """The stored form of a canonical value."""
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
        """Readable text for the document's owner; identifiers never become readable."""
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
