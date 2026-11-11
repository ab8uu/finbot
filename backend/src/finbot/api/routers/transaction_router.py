"""UC-07 Import Transaction Records.

Like documents, a record file arrives as the raw request body (CSV or XLSX),
with its name as a query parameter, so the plaintext is never spooled to a
temporary file; the 20 MB limit is enforced while reading. The import is
two-step: the upload answers with a preview and a proposed mapping, and
confirming the mapping starts the import. Every path is the signed-in
user's own; anyone else's import answers exactly like a missing one.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request, Response

from finbot.api.dependencies import CurrentUser, Reconciliation, import_rate_limited
from finbot.api.errors import problem_responses
from finbot.api.request_body import read_limited
from finbot.api.schemas.transactions import ImportPreviewResponse, ImportResponse, MappingBody
from finbot.application.transaction_import_service import ImportUpload
from finbot.domain.exceptions import ImportFileTooLargeError
from finbot.domain.models.transaction import MAX_IMPORT_BYTES, MAX_SOURCE_FILENAME_LENGTH

router = APIRouter(prefix="/transaction-imports", tags=["transactions"])

_UNAUTHORIZED = HTTPStatus.UNAUTHORIZED
_NO_CONSENT = HTTPStatus.FORBIDDEN
_NOT_FOUND = HTTPStatus.NOT_FOUND
_WRONG_STATE = HTTPStatus.CONFLICT
_TOO_LARGE = HTTPStatus.REQUEST_ENTITY_TOO_LARGE
_INVALID = HTTPStatus.UNPROCESSABLE_ENTITY
_MALFORMED = HTTPStatus.BAD_REQUEST
_THROTTLED = HTTPStatus.TOO_MANY_REQUESTS
_UNAVAILABLE = HTTPStatus.SERVICE_UNAVAILABLE

CSV_MEDIA_TYPE = "text/csv"
XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
ImportId = Annotated[UUID, Path(description="The import's id")]
_UPLOAD_BODY: dict[str, Any] = {
    "requestBody": {
        "required": True,
        "description": "The file itself: CSV, XLSX or JSON, at most 20 MB and 50,000 rows.",
        "content": {
            media_type: {"schema": {"type": "string", "format": "binary"}}
            for media_type in (CSV_MEDIA_TYPE, XLSX_MEDIA_TYPE, "application/json")
        },
    }
}


@router.post(
    "",
    status_code=HTTPStatus.CREATED,
    dependencies=[Depends(import_rate_limited)],
    openapi_extra=_UPLOAD_BODY,
    responses=problem_responses(
        _UNAUTHORIZED, _NO_CONSENT, _TOO_LARGE, _INVALID, _THROTTLED, _UNAVAILABLE
    ),
)
async def upload_records(
    request: Request,
    user: CurrentUser,
    services: Reconciliation,
    filename: Annotated[str, Query(min_length=1, max_length=MAX_SOURCE_FILENAME_LENGTH)],
) -> ImportPreviewResponse:
    """UC-07 steps 1-3: read the file, keep it encrypted, propose a mapping."""
    file = await read_limited(request, MAX_IMPORT_BYTES, ImportFileTooLargeError)
    preview = await services.imports.upload(ImportUpload(user.user_id, filename, file))
    return ImportPreviewResponse.of(preview)


@router.post(
    "/from-document/{document_id}",
    status_code=HTTPStatus.CREATED,
    dependencies=[Depends(import_rate_limited)],
    responses=problem_responses(
        _UNAUTHORIZED, _NO_CONSENT, _NOT_FOUND, _WRONG_STATE, _INVALID, _THROTTLED, _UNAVAILABLE
    ),
)
async def import_statement(
    user: CurrentUser,
    services: Reconciliation,
    document_id: Annotated[UUID, Path(description="A confirmed bank statement's id")],
) -> ImportPreviewResponse:
    """FR-DOC-01: a confirmed scanned statement's rows, offered for mapping like a CSV."""
    return ImportPreviewResponse.of(
        await services.statements.import_statement(user.user_id, document_id)
    )


@router.get("", responses=problem_responses(_UNAUTHORIZED, _UNAVAILABLE))
async def list_imports(user: CurrentUser, services: Reconciliation) -> list[ImportResponse]:
    """The user's imports, newest first."""
    return [ImportResponse.of(i) for i in await services.imports.list_imports(user.user_id)]


@router.get("/{import_id}", responses=problem_responses(_UNAUTHORIZED, _NOT_FOUND, _UNAVAILABLE))
async def get_import(
    import_id: ImportId, user: CurrentUser, services: Reconciliation
) -> ImportResponse:
    """One import; polled for progress while its rows are stored (E4.6)."""
    return ImportResponse.of(await services.imports.get_import(user.user_id, import_id))


@router.get(
    "/{import_id}/preview",
    responses=problem_responses(_UNAUTHORIZED, _NOT_FOUND, _WRONG_STATE, _UNAVAILABLE),
)
async def get_preview(
    import_id: ImportId, user: CurrentUser, services: Reconciliation
) -> ImportPreviewResponse:
    """The preview again, while the upload waits for its mapping."""
    return ImportPreviewResponse.of(await services.imports.preview(user.user_id, import_id))


@router.put(
    "/{import_id}/mapping",
    status_code=HTTPStatus.ACCEPTED,
    responses=problem_responses(
        _MALFORMED, _UNAUTHORIZED, _NO_CONSENT, _NOT_FOUND, _WRONG_STATE, _INVALID, _UNAVAILABLE
    ),
)
async def confirm_mapping(
    import_id: ImportId, body: MappingBody, user: CurrentUser, services: Reconciliation
) -> ImportResponse:
    """UC-07 step 4 and E2.4: a complete mapping starts the import in the background."""
    importing = await services.imports.confirm_mapping(user.user_id, import_id, body.to_mapping())
    return ImportResponse.of(importing)


@router.get(
    "/{import_id}/rejected-rows",
    response_class=Response,
    responses={
        HTTPStatus.OK: {"content": {CSV_MEDIA_TYPE: {"schema": {"type": "string"}}}},
        **problem_responses(_UNAUTHORIZED, _NOT_FOUND, _UNAVAILABLE),
    },
)
async def download_rejected_rows(
    import_id: ImportId, user: CurrentUser, services: Reconciliation
) -> Response:
    """A2.7: the rejected rows with the reason on each, to correct and re-import."""
    content = await services.imports.rejected_rows_file(user.user_id, import_id)
    return Response(
        content=content,
        media_type=f"{CSV_MEDIA_TYPE}; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="rejected-rows-{import_id}.csv"',
            "Cache-Control": "no-store",
        },
    )
