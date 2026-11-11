"""The typed state the ingestion graph passes from node to node.

The raw file, its data key and the raw OCR text live only here, in the
worker's memory, for the duration of one run. Nothing in this state is
logged, and only the masked text is ever written anywhere (encrypted).
"""

from __future__ import annotations

from typing import TypedDict
from uuid import UUID

from finbot.domain.enums import DocumentStatus, DocumentType, RejectionReason
from finbot.domain.models.extracted_field import ExtractedField
from finbot.interfaces.ocr_engine import OcrResult
from finbot.services.document_intelligence.page_renderer import PageImage


class IngestionState(TypedDict, total=False):
    """One document's journey through UC-04 steps 4-10."""

    document_id: UUID
    user_id: UUID
    tax_year: int
    document_type: DocumentType
    mime_type: str
    storage_ref: str
    file: bytes
    data_key: bytes
    pages: tuple[PageImage, ...]
    ocr: OcrResult
    rejection: RejectionReason
    fields: tuple[ExtractedField, ...]
    outcome: DocumentStatus
