from __future__ import annotations

import asyncio

from finbot.domain.enums import RejectionReason
from finbot.orchestration.state import IngestionState
from finbot.services.document_intelligence.image_quality import assess
from finbot.services.document_intelligence.page_renderer import (
    UnreadableDocumentError,
    render_pages,
)


class CheckQuality:
    async def __call__(self, state: IngestionState) -> IngestionState:
        try:
            pages = await asyncio.to_thread(render_pages, state["file"], state["mime_type"])
        except UnreadableDocumentError:
            return {"rejection": RejectionReason.UNREADABLE_FILE}
        if not assess(pages).acceptable:
            return {"rejection": RejectionReason.IMAGE_QUALITY_TOO_LOW}
        return {"pages": pages}
