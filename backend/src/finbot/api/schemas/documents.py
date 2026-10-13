"""Request and response bodies for documents (UC-04, UC-06)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from finbot.application.document_review_service import CheckedValue
from finbot.application.document_views import DocumentDetail, FieldView, ShownValue
from finbot.domain.enums import DocumentStatus, DocumentType, FieldProtection, RejectionReason
from finbot.domain.models.document import FinancialDocument
from finbot.domain.models.extracted_field import IssueSeverity, SourceRegion, ValidationIssue

FIELD_NAME_MAX_LENGTH = 64
FIELD_VALUE_MAX_LENGTH = 200

FieldName = Annotated[str, StringConstraints(min_length=1, max_length=FIELD_NAME_MAX_LENGTH)]
FieldValue = Annotated[str, StringConstraints(min_length=1, max_length=FIELD_VALUE_MAX_LENGTH)]


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FieldCheckRequest(_Request):
    """UC-06 step 6: a value to check, which is not saved."""

    field_name: FieldName
    value: FieldValue


class ConfirmationRequest(_Request):
    """UC-06 steps 7-8: corrections to apply, keyed by field name, and the confirmation."""

    corrections: dict[FieldName, FieldValue] = Field(default_factory=dict, max_length=100)


class IssueResponse(BaseModel):
    """A stable reason code; ERROR blocks confirmation, WARNING only flags."""

    code: str
    severity: IssueSeverity

    @classmethod
    def of(cls, issue: ValidationIssue) -> IssueResponse:
        """Copy a domain issue."""
        return cls(code=issue.code, severity=issue.severity)


class ShownValueResponse(BaseModel):
    """Readable text, or for an identifier only its last four characters."""

    text: str | None
    last_four: str | None

    @classmethod
    def of(cls, value: ShownValue | None) -> ShownValueResponse | None:
        """Copy a shown value."""
        return None if value is None else cls(text=value.text, last_four=value.last_four)


class SourceRegionResponse(BaseModel):
    """Where on which page the value was read, as fractions of the page."""

    page: int
    x: float
    y: float
    width: float
    height: float

    @classmethod
    def of(cls, region: SourceRegion | None) -> SourceRegionResponse | None:
        """Copy a region; None when layout data is missing (UC-06 E2.4)."""
        if region is None:
            return None
        return cls(
            page=region.page, x=region.x, y=region.y, width=region.width, height=region.height
        )


class FieldResponse(BaseModel):
    """One field on the review screen."""

    name: str
    protection: FieldProtection
    original: ShownValueResponse | None
    corrected: ShownValueResponse | None
    confidence: float
    flagged: bool
    is_confirmed: bool
    issues: list[IssueResponse]
    source_region: SourceRegionResponse | None

    @classmethod
    def of(cls, field: FieldView) -> FieldResponse:
        """Copy a field view."""
        return cls(
            name=field.name,
            protection=field.protection,
            original=ShownValueResponse.of(field.original),
            corrected=ShownValueResponse.of(field.corrected),
            confidence=field.confidence,
            flagged=field.flagged,
            is_confirmed=field.is_confirmed,
            issues=[IssueResponse.of(issue) for issue in field.issues],
            source_region=SourceRegionResponse.of(field.source_region),
        )


class DocumentResponse(BaseModel):
    """A document's state, without its content."""

    document_id: UUID
    document_type: DocumentType
    tax_year: int
    status: DocumentStatus
    uploaded_at: datetime
    page_count: int | None
    confidence_score: float | None
    rejection_reason: RejectionReason | None

    @classmethod
    def of(cls, document: FinancialDocument) -> DocumentResponse:
        """Project the domain document onto the public fields."""
        return cls(
            document_id=document.document_id,
            document_type=document.document_type,
            tax_year=document.tax_year,
            status=document.status,
            uploaded_at=document.uploaded_at,
            page_count=document.page_count,
            confidence_score=document.confidence_score,
            rejection_reason=document.rejection_reason,
        )


class DocumentDetailResponse(DocumentResponse):
    """A document and its fields."""

    fields: list[FieldResponse]

    @classmethod
    def of_detail(cls, detail: DocumentDetail) -> DocumentDetailResponse:
        """Copy a document detail."""
        return cls(
            **DocumentResponse.of(detail.document).model_dump(),
            fields=[FieldResponse.of(field) for field in detail.fields],
        )


class FieldCheckResponse(BaseModel):
    """The verdict on a checked value: its canonical form, or why it is refused."""

    field_name: str
    canonical: str | None
    issues: list[IssueResponse]

    @classmethod
    def of(cls, checked: CheckedValue) -> FieldCheckResponse:
        """Copy a checked value."""
        return cls(
            field_name=checked.field_name,
            canonical=checked.canonical,
            issues=[IssueResponse.of(issue) for issue in checked.issues],
        )
