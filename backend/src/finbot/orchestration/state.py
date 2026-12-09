from __future__ import annotations

from typing import TypedDict
from uuid import UUID

from finbot.domain.enums import DocumentStatus, DocumentType, RejectionReason
from finbot.domain.models.extracted_field import ExtractedField
from finbot.interfaces.ocr_engine import OcrResult
from finbot.services.document_intelligence.page_renderer import PageImage


class IngestionState(TypedDict, total=False):
    document_id: UUID
    user_id: UUID
    tax_year: int
    document_type: DocumentType
    detect_type: bool
    mime_type: str
    storage_ref: str
    file: bytes
    data_key: bytes
    pages: tuple[PageImage, ...]
    ocr: OcrResult
    rejection: RejectionReason
    fields: tuple[ExtractedField, ...]
    outcome: DocumentStatus
