"""Simple reads of the user's own documents (brief section 2: no orchestrator)."""

from __future__ import annotations

import asyncio
import io
from collections.abc import Sequence
from uuid import UUID

from PIL import Image

from finbot.application.document_service import owned_document
from finbot.application.document_views import DocumentDetail, FieldPresenter
from finbot.domain.exceptions import DocumentNotFoundError
from finbot.domain.models.document import ORIGINAL_PART, FinancialDocument, part_context, part_ref
from finbot.interfaces.blob_store import IBlobStore
from finbot.interfaces.document_cipher import IDocumentCipher
from finbot.interfaces.repositories.unit_of_work import UnitOfWorkFactory
from finbot.services.document_intelligence.page_renderer import render_pages


class DocumentQueryService:
    """Lists, details and page images, each for the document's owner only."""

    def __init__(
        self,
        *,
        unit_of_work: UnitOfWorkFactory,
        blob_store: IBlobStore,
        cipher: IDocumentCipher,
        presenter: FieldPresenter,
        confidence_threshold: float,
    ) -> None:
        """Everything is injected; this class reads no configuration."""
        self._unit_of_work = unit_of_work
        self._blobs = blob_store
        self._cipher = cipher
        self._presenter = presenter
        self._threshold = confidence_threshold

    async def list_documents(self, user_id: UUID) -> Sequence[FinancialDocument]:
        """The user's documents, newest first, discarded ones excluded."""
        async with self._unit_of_work() as unit:
            return await unit.documents.list_for_user(user_id)

    async def get_detail(self, user_id: UUID, document_id: UUID) -> DocumentDetail:
        """A document with its fields as its owner may see them (UC-06 step 2)."""
        async with self._unit_of_work() as unit:
            document = await owned_document(unit, user_id, document_id)
            fields = tuple(await unit.documents.list_fields(document_id))
        return self._presenter.detail(document, fields, self._threshold)

    async def page_image(self, user_id: UUID, document_id: UUID, page: int) -> bytes:
        """One page as PNG, for showing a value beside its source region (UC-06 step 4)."""
        async with self._unit_of_work() as unit:
            document = await owned_document(unit, user_id, document_id)
        if document.storage_ref is None or document.wrapped_data_key is None:
            raise DocumentNotFoundError("document content no longer exists")
        key = self._cipher.unwrap(document.wrapped_data_key)
        sealed = await self._blobs.get(part_ref(document.storage_ref, ORIGINAL_PART))
        file = self._cipher.decrypt(
            key, sealed, context=part_context(document.document_id, ORIGINAL_PART)
        )
        return await asyncio.to_thread(_page_as_png, file, document.mime_type, page)


def _page_as_png(file: bytes, mime_type: str, page: int) -> bytes:
    pages = render_pages(file, mime_type)
    if not 1 <= page <= len(pages):
        raise DocumentNotFoundError("no such page")
    buffer = io.BytesIO()
    Image.fromarray(pages[page - 1].rgb).save(buffer, "PNG", optimize=True)
    return buffer.getvalue()
