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
    text: str | None
    last_four: str | None


@dataclass(frozen=True, slots=True)
class FieldView:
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
    document: FinancialDocument
    fields: tuple[FieldView, ...]


class FieldPresenter:
    def __init__(self, *, field_protector: FieldProtector, cipher: IDocumentCipher) -> None:
        self._protector = field_protector
        self._cipher = cipher

    def detail(
        self, document: FinancialDocument, fields: tuple[ExtractedField, ...], threshold: float
    ) -> DocumentDetail:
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
