"""IDocumentRepository over PostgreSQL.

The only place that knows how a ``StoredValue`` maps onto the protection
columns of ``extracted_fields``. The table's CHECK constraints reject any
mapping that would put readable identifier text into the database.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from finbot.domain.enums import DocumentStatus
from finbot.domain.models.document import FinancialDocument
from finbot.domain.models.extracted_field import (
    EncryptedText,
    ExtractedField,
    IssueSeverity,
    PlainValue,
    ProtectedIdentifier,
    SourceRegion,
    StoredValue,
    ValidationIssue,
)
from finbot.infrastructure.database.tables import document as tables


class SqlDocumentRepository:
    """Documents and their fields."""

    def __init__(self, session: AsyncSession) -> None:
        """Operates inside the unit of work's session and transaction."""
        self._session = session

    async def add(self, document: FinancialDocument) -> None:
        """Store a newly uploaded document."""
        row = tables.FinancialDocument(document_id=document.document_id)
        _copy_document(document, row)
        self._session.add(row)
        await self._session.flush()

    async def get(self, document_id: UUID, *, for_update: bool = False) -> FinancialDocument | None:
        """One document, optionally locked."""
        row = await self._row(document_id, for_update=for_update)
        return _to_document(row) if row is not None else None

    async def list_for_user(self, user_id: UUID) -> Sequence[FinancialDocument]:
        """The user's visible documents, newest first."""
        statement = (
            select(tables.FinancialDocument)
            .where(
                tables.FinancialDocument.user_id == user_id,
                tables.FinancialDocument.status != DocumentStatus.DISCARDED,
            )
            .order_by(tables.FinancialDocument.uploaded_at.desc())
        )
        rows = (await self._session.execute(statement)).scalars()
        return [_to_document(row) for row in rows]

    async def list_undiscarded_for_user(
        self, user_id: UUID, *, for_update: bool = False
    ) -> Sequence[FinancialDocument]:
        """Everything consent withdrawal must discard."""
        statement = select(tables.FinancialDocument).where(
            tables.FinancialDocument.user_id == user_id,
            tables.FinancialDocument.status != DocumentStatus.DISCARDED,
        )
        if for_update:
            statement = statement.with_for_update()
        return [_to_document(row) for row in (await self._session.execute(statement)).scalars()]

    async def save(self, document: FinancialDocument) -> None:
        """Persist the document's new state."""
        row = await self._row(document.document_id, for_update=False)
        if row is None:
            raise LookupError("document to save does not exist")
        _copy_document(document, row)
        await self._session.flush()

    async def replace_fields(self, document_id: UUID, fields: Sequence[ExtractedField]) -> None:
        """Drop any previous extraction and store ``fields``."""
        await self.delete_fields(document_id)
        for field in fields:
            row = tables.ExtractedField(field_id=field.field_id)
            _copy_field(field, row)
            self._session.add(row)
        await self._session.flush()

    async def list_fields(self, document_id: UUID) -> Sequence[ExtractedField]:
        """Fields in the order they were stored."""
        statement = (
            select(tables.ExtractedField)
            .where(tables.ExtractedField.document_id == document_id)
            .order_by(tables.ExtractedField.created_at, tables.ExtractedField.field_name)
        )
        return [_to_field(row) for row in (await self._session.execute(statement)).scalars()]

    async def save_field(self, field: ExtractedField) -> None:
        """Persist a correction or confirmation."""
        row = await self._session.get(tables.ExtractedField, field.field_id)
        if row is None:
            raise LookupError("field to save does not exist")
        _copy_field(field, row)
        await self._session.flush()

    async def delete_fields(self, document_id: UUID) -> None:
        """Remove every field of the document."""
        await self._session.execute(
            delete(tables.ExtractedField).where(tables.ExtractedField.document_id == document_id)
        )

    async def _row(self, document_id: UUID, *, for_update: bool) -> tables.FinancialDocument | None:
        statement = select(tables.FinancialDocument).where(
            tables.FinancialDocument.document_id == document_id
        )
        if for_update:
            statement = statement.with_for_update()
        return (await self._session.execute(statement)).scalar_one_or_none()


def _copy_document(document: FinancialDocument, row: tables.FinancialDocument) -> None:
    row.user_id = document.user_id
    row.document_type = document.document_type
    row.tax_year = document.tax_year
    row.mime_type = document.mime_type
    row.status = document.status
    row.confidence_score = document.confidence_score
    row.page_count = document.page_count
    row.rejection_reason = document.rejection_reason
    row.storage_ref = document.storage_ref
    row.encrypted_data_key = document.wrapped_data_key
    row.uploaded_at = document.uploaded_at
    row.discarded_at = document.discarded_at


def _to_document(row: tables.FinancialDocument) -> FinancialDocument:
    return FinancialDocument(
        document_id=row.document_id,
        user_id=row.user_id,
        document_type=row.document_type,
        tax_year=row.tax_year,
        mime_type=row.mime_type,
        status=row.status,
        uploaded_at=row.uploaded_at,
        storage_ref=row.storage_ref,
        wrapped_data_key=row.encrypted_data_key,
        page_count=row.page_count,
        confidence_score=row.confidence_score,
        rejection_reason=row.rejection_reason,
        discarded_at=row.discarded_at,
    )


@dataclass(frozen=True, slots=True)
class _ValueColumns:
    """One stored value spread across the text, digest and ciphertext columns."""

    text: str | None = None
    digest: str | None = None
    last4: str | None = None
    ciphertext: bytes | None = None


def _columns_of(value: StoredValue | None) -> _ValueColumns:
    match value:
        case PlainValue(text=text):
            return _ValueColumns(text=text)
        case ProtectedIdentifier(digest=digest, last4=last4):
            return _ValueColumns(digest=digest, last4=last4)
        case EncryptedText(ciphertext=ciphertext):
            return _ValueColumns(ciphertext=ciphertext)
        case None:
            return _ValueColumns()


def _value_of(columns: _ValueColumns) -> StoredValue | None:
    if columns.text is not None:
        return PlainValue(columns.text)
    if columns.digest is not None and columns.last4 is not None:
        return ProtectedIdentifier(columns.digest, columns.last4)
    if columns.ciphertext is not None:
        return EncryptedText(columns.ciphertext)
    return None


def _copy_field(field: ExtractedField, row: tables.ExtractedField) -> None:
    original, corrected = _columns_of(field.original), _columns_of(field.corrected)
    row.document_id = field.document_id
    row.field_name = field.field_name
    row.protection = field.protection
    row.confidence = field.confidence
    row.is_confirmed = field.is_confirmed
    row.source_region = _region_json(field.source_region)
    row.validation_issues = [
        {"code": issue.code, "severity": issue.severity.value} for issue in field.issues
    ]
    row.original_value, row.corrected_value = original.text, corrected.text
    row.original_digest, row.corrected_digest = original.digest, corrected.digest
    row.original_last4, row.corrected_last4 = original.last4, corrected.last4
    row.original_ciphertext, row.corrected_ciphertext = original.ciphertext, corrected.ciphertext


def _to_field(row: tables.ExtractedField) -> ExtractedField:
    return ExtractedField(
        field_id=row.field_id,
        document_id=row.document_id,
        field_name=row.field_name,
        protection=row.protection,
        original=_value_of(
            _ValueColumns(
                row.original_value, row.original_digest, row.original_last4, row.original_ciphertext
            )
        ),
        corrected=_value_of(
            _ValueColumns(
                row.corrected_value,
                row.corrected_digest,
                row.corrected_last4,
                row.corrected_ciphertext,
            )
        ),
        confidence=row.confidence,
        is_confirmed=row.is_confirmed,
        source_region=_region_of(row.source_region),
        issues=tuple(
            ValidationIssue(issue["code"], IssueSeverity(issue["severity"]))
            for issue in row.validation_issues
        ),
    )


def _region_json(region: SourceRegion | None) -> dict[str, Any] | None:
    if region is None:
        return None
    return {
        "page": region.page,
        "x": region.x,
        "y": region.y,
        "width": region.width,
        "height": region.height,
    }


def _region_of(data: dict[str, Any] | None) -> SourceRegion | None:
    if data is None:
        return None
    return SourceRegion(
        page=int(data["page"]),
        x=float(data["x"]),
        y=float(data["y"]),
        width=float(data["width"]),
        height=float(data["height"]),
    )
