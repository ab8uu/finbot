"""UC-04 Upload Financial Document and UC-06 Review Extracted Fields.

Uploads arrive as the raw file body (``application/pdf``, ``image/jpeg`` or
``image/png``) with the document type and tax year as query parameters,
not as a multipart form. Starlette spools a multipart upload over 1 MB to a
temporary file, which would put the plaintext document on disk; the brief
forbids that. The raw body is read into memory with the 10 MB limit
enforced while reading, so an oversized body is never held in full.

Every path is the signed-in user's own: a document that is not theirs
answers exactly like one that does not exist.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request, Response

from finbot.api.dependencies import CurrentUser, Documents, upload_rate_limited
from finbot.api.errors import problem_responses
from finbot.api.schemas.documents import (
    ConfirmationRequest,
    DocumentDetailResponse,
    DocumentResponse,
    FieldCheckRequest,
    FieldCheckResponse,
)
from finbot.application.document_service import UploadCommand
from finbot.domain.enums import DocumentType
from finbot.domain.exceptions import FileTooLargeError
from finbot.domain.field_values import MAX_TAX_YEAR, MIN_TAX_YEAR
from finbot.domain.models.document import MAX_UPLOAD_BYTES
from finbot.services.document_intelligence.page_renderer import MAX_PAGES, SUPPORTED_MIME_TYPES

router = APIRouter(prefix="/documents", tags=["documents"])

_UNAUTHORIZED = HTTPStatus.UNAUTHORIZED
_NO_CONSENT = HTTPStatus.FORBIDDEN
_NOT_FOUND = HTTPStatus.NOT_FOUND
_WRONG_STATE = HTTPStatus.CONFLICT
_TOO_LARGE = HTTPStatus.REQUEST_ENTITY_TOO_LARGE
_INVALID = HTTPStatus.UNPROCESSABLE_ENTITY
_MALFORMED = HTTPStatus.BAD_REQUEST
_THROTTLED = HTTPStatus.TOO_MANY_REQUESTS
_UNAVAILABLE = HTTPStatus.SERVICE_UNAVAILABLE

DocumentId = Annotated[UUID, Path(description="The document's id")]
_UPLOAD_BODY: dict[str, Any] = {
    "requestBody": {
        "required": True,
        "description": "The file itself: a PDF, JPEG or PNG of at most 10 MB.",
        "content": {
            mime_type: {"schema": {"type": "string", "format": "binary"}}
            for mime_type in sorted(SUPPORTED_MIME_TYPES)
        },
    }
}


@router.post(
    "",
    status_code=HTTPStatus.ACCEPTED,
    dependencies=[Depends(upload_rate_limited)],
    openapi_extra=_UPLOAD_BODY,
    responses=problem_responses(
        _UNAUTHORIZED, _NO_CONSENT, _TOO_LARGE, _INVALID, _THROTTLED, _UNAVAILABLE
    ),
)
async def upload_document(
    request: Request,
    user: CurrentUser,
    documents: Documents,
    document_type: Annotated[DocumentType, Query()],
    tax_year: Annotated[int, Query(ge=MIN_TAX_YEAR, le=MAX_TAX_YEAR)],
) -> DocumentResponse:
    """UC-04 steps 1-3: store the file encrypted and queue it for processing.

    Answers 202: reading the document happens in the background, and the
    client polls the document until it leaves the processing states.
    """
    file = await _read_limited(request, MAX_UPLOAD_BYTES)
    document = await documents.documents.upload(
        UploadCommand(user.user_id, document_type, tax_year, file)
    )
    return DocumentResponse.of(document)


@router.get("", responses=problem_responses(_UNAUTHORIZED, _UNAVAILABLE))
async def list_documents(user: CurrentUser, documents: Documents) -> list[DocumentResponse]:
    """The user's documents, newest first."""
    return [DocumentResponse.of(d) for d in await documents.queries.list_documents(user.user_id)]


@router.get("/{document_id}", responses=problem_responses(_UNAUTHORIZED, _NOT_FOUND, _UNAVAILABLE))
async def get_document(
    document_id: DocumentId, user: CurrentUser, documents: Documents
) -> DocumentDetailResponse:
    """UC-06 step 2: the document and every field, flagged ones marked."""
    detail = await documents.queries.get_detail(user.user_id, document_id)
    return DocumentDetailResponse.of_detail(detail)


@router.get(
    "/{document_id}/pages/{page}",
    response_class=Response,
    responses={
        HTTPStatus.OK: {
            "content": {"image/png": {"schema": {"type": "string", "format": "binary"}}}
        },
        **problem_responses(_UNAUTHORIZED, _NOT_FOUND, _INVALID, _UNAVAILABLE),
    },
)
async def get_page_image(
    document_id: DocumentId,
    page: Annotated[int, Path(ge=1, le=MAX_PAGES)],
    user: CurrentUser,
    documents: Documents,
) -> Response:
    """UC-06 step 4: one page, to show a value beside its source region."""
    png = await documents.queries.page_image(user.user_id, document_id, page)
    return Response(content=png, media_type="image/png", headers={"Cache-Control": "no-store"})


@router.post(
    "/{document_id}/field-checks",
    responses=problem_responses(_MALFORMED, _UNAUTHORIZED, _NOT_FOUND, _INVALID, _UNAVAILABLE),
)
async def check_field(
    document_id: DocumentId, body: FieldCheckRequest, user: CurrentUser, documents: Documents
) -> FieldCheckResponse:
    """UC-06 step 6: would this value be accepted? Nothing is saved."""
    checked = await documents.review.check_value(
        user.user_id, document_id, body.field_name, body.value
    )
    return FieldCheckResponse.of(checked)


@router.post(
    "/{document_id}/confirmation",
    responses=problem_responses(
        _MALFORMED, _UNAUTHORIZED, _NOT_FOUND, _WRONG_STATE, _INVALID, _UNAVAILABLE
    ),
)
async def confirm_document(
    document_id: DocumentId, body: ConfirmationRequest, user: CurrentUser, documents: Documents
) -> DocumentResponse:
    """UC-06 steps 7-8: apply the corrections and confirm the record, all or nothing."""
    confirmed = await documents.review.confirm(user.user_id, document_id, body.corrections)
    return DocumentResponse.of(confirmed)


@router.delete(
    "/{document_id}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses=problem_responses(_UNAUTHORIZED, _NOT_FOUND, _UNAVAILABLE),
)
async def discard_document(
    document_id: DocumentId, user: CurrentUser, documents: Documents
) -> Response:
    """UC-04 A3.11: the content is destroyed; the record and its audit trail remain."""
    await documents.documents.discard(user.user_id, document_id)
    return Response(status_code=HTTPStatus.NO_CONTENT)


async def _read_limited(request: Request, limit: int) -> bytes:
    """The request body, refusing as soon as it passes ``limit`` bytes."""
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > limit:
        raise FileTooLargeError("file exceeds 10 MB")
    chunks: list[bytes] = []
    received = 0
    async for chunk in request.stream():
        received += len(chunk)
        if received > limit:
            raise FileTooLargeError("file exceeds 10 MB")
        chunks.append(chunk)
    return b"".join(chunks)
