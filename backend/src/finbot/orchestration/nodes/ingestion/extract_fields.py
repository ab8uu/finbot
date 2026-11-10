"""Node: UC-04 steps 7-9, extract, normalise, validate, score and protect fields."""

from __future__ import annotations

from uuid import UUID, uuid4

from finbot.domain.document_kinds import kind_of
from finbot.domain.enums import AuditAction, DocumentStatus
from finbot.domain.models.extracted_field import ExtractedField, SourceRegion, StoredValue
from finbot.interfaces.ocr_engine import BoundingBox
from finbot.orchestration.nodes.ingestion.dependencies import IngestionDependencies
from finbot.orchestration.state import IngestionState
from finbot.services.document_intelligence.confidence_scorer import legibility, score
from finbot.services.document_intelligence.field_extractor import extract_document
from finbot.services.document_intelligence.field_normalizer import CheckedField, check_fields
from finbot.services.document_intelligence.page_renderer import PageImage


class ExtractFields:
    """Every field of the document, read from the raw text, stored protected."""

    def __init__(self, dependencies: IngestionDependencies) -> None:
        """Dependencies are shared by every run."""
        self._deps = dependencies

    async def __call__(self, state: IngestionState) -> IngestionState:
        """Move to Extracting, then build the fields; persisting them is the next node's job."""
        await self._deps.record_transition(
            state["document_id"],
            DocumentStatus.EXTRACTING,
            AuditAction.DOCUMENT_EXTRACTION_STARTED,
        )
        kind = kind_of(state["document_type"])
        raw_fields = extract_document(kind, state["ocr"], state["tax_year"])
        checked = check_fields(raw_fields, kind=kind, tax_year=state["tax_year"])
        pages = {page.number: page for page in state["pages"]}
        return {
            "fields": tuple(
                self._field(state["document_id"], state["data_key"], field, pages)
                for field in checked
            )
        }

    def _field(
        self,
        document_id: UUID,
        data_key: bytes,
        checked: CheckedField,
        pages: dict[int, PageImage],
    ) -> ExtractedField:
        raw = checked.raw
        page = pages.get(raw.page) if raw.page is not None else None
        confidence = 0.0
        region = None
        if raw.box is not None and page is not None:
            confidence = score(
                recognition=raw.recognition,
                location=raw.location,
                legibility_factor=legibility(page, raw.box),
            )
            region = _region(page, raw.box)
        stored: StoredValue | None = None
        if checked.canonical is not None:
            stored = self._deps.field_protector.protect(
                raw.spec, checked.canonical, data_key=data_key, document_id=document_id
            )
        return ExtractedField(
            field_id=uuid4(),
            document_id=document_id,
            field_name=raw.spec.name,
            protection=raw.spec.protection,
            original=stored,
            confidence=confidence,
            source_region=region,
            issues=checked.issues,
        )


def _region(page: PageImage, box: BoundingBox) -> SourceRegion:
    """The box as fractions of the page, so it scales with the displayed image."""
    return SourceRegion(
        page=page.number,
        x=round(box.left / page.width, 4),
        y=round(box.top / page.height, 4),
        width=round(box.width / page.width, 4),
        height=round(box.height / page.height, 4),
    )
