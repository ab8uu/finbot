"""What the owner of a document is shown: plain values, their own names, never identifiers.

A document's fields are stored protected (brief section 8). For display, plain
values are shown as they are, names are decrypted for their owner, and
identifiers show only their last four characters - the full CNIC, NTN or
IBAN cannot be shown because it is not stored anywhere.
"""

from __future__ import annotations

from dataclasses import dataclass

from finbot.domain.enums import FieldProtection
from finbot.domain.models.document import FinancialDocument
from finbot.domain.models.extracted_field import (
    ExtractedField,
    ProtectedIdentifier,
    SourceRegion,
    StoredValue,
    ValidationIssue,
)
from finbot.interfaces.document_cipher import IDocumentCipher
from finbot.services.document_intelligence.field_protection import FieldProtector


@dataclass(frozen=True, slots=True)
class ShownValue:
    """A value as displayed: readable text, or only an identifier's last four characters."""

    text: str | None
    last_four: str | None


@dataclass(frozen=True, slots=True)
class FieldView:
    """One field on the review screen (UC-06 step 2)."""

    name: str
    protection: FieldProtection
    original: ShownValue | None
    corrected: ShownValue | None
    confidence: float
    flagged: bool
    is_confirmed: bool
    issues: tuple[ValidationIssue, ...]
    source_region: SourceRegion | None


@dataclass(frozen=True, slots=True)
class DocumentDetail:
    """A document with its fields, ready to review."""

    document: FinancialDocument
    fields: tuple[FieldView, ...]


class FieldPresenter:
    """Turns stored fields into what their owner may see."""

    def __init__(self, *, field_protector: FieldProtector, cipher: IDocumentCipher) -> None:
        """Decryption happens here and only for the document's owner."""
        self._protector = field_protector
        self._cipher = cipher

    def detail(
        self, document: FinancialDocument, fields: tuple[ExtractedField, ...], threshold: float
    ) -> DocumentDetail:
        """The document and every field as shown."""
        key = (
            self._cipher.unwrap(document.wrapped_data_key)
            if document.wrapped_data_key is not None
            else None
        )
        views = tuple(
            FieldView(
                name=field.field_name,
                protection=field.protection,
                original=self._shown(document, field.field_name, field.original, key),
                corrected=self._shown(document, field.field_name, field.corrected, key),
                confidence=field.confidence,
                flagged=field.is_flagged(threshold),
                is_confirmed=field.is_confirmed,
                issues=field.issues,
                source_region=field.source_region,
            )
            for field in fields
        )
        return DocumentDetail(document=document, fields=views)

    def _shown(
        self,
        document: FinancialDocument,
        field_name: str,
        value: StoredValue | None,
        key: bytes | None,
    ) -> ShownValue | None:
        if value is None:
            return None
        if isinstance(value, ProtectedIdentifier):
            return ShownValue(text=None, last_four=value.last4)
        text = self._protector.reveal(
            field_name, value, data_key=key, document_id=document.document_id
        )
        return ShownValue(text=text, last_four=None)
