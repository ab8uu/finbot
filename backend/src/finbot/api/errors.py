"""Maps every failure to an RFC 7807 problem+json response with a stable code.

Clients branch on ``code``; ``title`` is a fixed, safe phrase per code. Internal
messages, stack traces and submitted values never reach the response body -
UC-02 requires that a failure must not reveal whether an email exists, and the
simplest way to guarantee that everywhere is to never echo internals at all.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from http import HTTPStatus
from typing import Any, cast

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.routing import Match
from starlette.types import ASGIApp, ExceptionHandler, Message, Receive, Scope, Send

from finbot.domain.exceptions import (
    FieldValidationError,
    FinBotError,
    ImportFileError,
    InvalidTokenError,
)
from finbot.infrastructure.logging import CORRELATION_ID_KEY, describe_stack, get_logger

PROBLEM_CONTENT_TYPE = "application/problem+json"
PROBLEM_TYPE_PREFIX = "urn:finbot:problem:"
VALIDATION_FAILED_CODE = "request.validation_failed"
INTERNAL_ERROR_CODE = "internal.error"
_HTTP_CODES: dict[int, str] = {
    HTTPStatus.BAD_REQUEST: "request.malformed",
    HTTPStatus.NOT_FOUND: "http.not_found",
    HTTPStatus.METHOD_NOT_ALLOWED: "http.method_not_allowed",
    HTTPStatus.UNAUTHORIZED: "http.unauthorized",
    HTTPStatus.FORBIDDEN: "http.forbidden",
}
_GENERIC_HTTP_CODE = "http.error"
_HTTP_METHODS = ("DELETE", "GET", "HEAD", "OPTIONS", "PATCH", "POST", "PUT")
# RFC 6750 section 3: a rejected bearer token is answered with this challenge.
_BEARER_CHALLENGE = {"WWW-Authenticate": 'Bearer error="invalid_token"'}

_logger = get_logger(__name__)


class FieldError(BaseModel):
    """One invalid request field. The submitted value is deliberately omitted."""

    location: list[str]
    message: str
    type: str
    row: int | None = None
    column: int | None = None


class ProblemDetail(BaseModel):
    """RFC 7807 body, extended with FinBot's stable ``code`` and the correlation id."""

    type: str
    title: str
    status: int
    code: str
    correlation_id: str | None = None
    errors: list[FieldError] | None = None


def problem_responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """OpenAPI entries for the problem responses an operation can return.

    Declaring them keeps the schema honest (clients and the contract tests see
    every status an endpoint can produce) and replaces FastAPI's default 422.
    """
    return {
        status: {"model": ProblemDetail, "description": HTTPStatus(status).phrase}
        for status in statuses
    }


def use_problem_media_type(openapi_schema: dict[str, Any]) -> dict[str, Any]:
    """Document problem bodies as ``application/problem+json``, which is what is sent.

    FastAPI files every response model under ``application/json``; this moves
    the ones that use ``ProblemDetail``. Idempotent, so it is safe on a cached schema.
    """
    problem_ref = f"#/components/schemas/{ProblemDetail.__name__}"
    for path_item in openapi_schema.get("paths", {}).values():
        for operation in path_item.values():
            for response in operation.get("responses", {}).values():
                content = response.get("content", {})
                body = content.get("application/json")
                if body is not None and body.get("schema", {}).get("$ref") == problem_ref:
                    content[PROBLEM_CONTENT_TYPE] = content.pop("application/json")
    return openapi_schema


def build_problem_response(
    *,
    status: int,
    code: str,
    correlation_id: str | None,
    errors: Sequence[FieldError] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    """Render a problem response; the title comes from the HTTP status, never from input."""
    problem = ProblemDetail(
        type=f"{PROBLEM_TYPE_PREFIX}{code}",
        title=HTTPStatus(status).phrase,
        status=status,
        code=code,
        correlation_id=correlation_id,
        errors=list(errors) if errors is not None else None,
    )
    return JSONResponse(
        status_code=status,
        content=problem.model_dump(exclude_none=True),
        media_type=PROBLEM_CONTENT_TYPE,
        headers=dict(headers) if headers is not None else None,
    )


def _correlation_id_of(request: Request) -> str | None:
    value: Any = getattr(request.state, CORRELATION_ID_KEY, None)
    return value if isinstance(value, str) else None


async def _handle_finbot_error(request: Request, error: FinBotError) -> JSONResponse:
    _logger.info("request_failed", code=error.code, status=error.http_status)
    return build_problem_response(
        status=error.http_status,
        code=error.code,
        correlation_id=_correlation_id_of(request),
        errors=_field_errors_of(error),
        headers=_BEARER_CHALLENGE if isinstance(error, InvalidTokenError) else None,
    )


def _field_errors_of(error: FinBotError) -> list[FieldError] | None:
    """A business-rule rejection names its field and stable reason codes, never the value.

    An unreadable record file names the row and column where reading stopped
    (UC-07 E1.1), still without the cell's content.
    """
    if isinstance(error, ImportFileError):
        return [
            FieldError(
                location=["body"],
                message=error.reason,
                type=error.reason,
                row=error.row,
                column=error.column,
            )
        ]
    if not isinstance(error, FieldValidationError):
        return None
    return [
        FieldError(location=["body", error.field], message=reason, type=reason)
        for reason in error.reasons
    ]


async def _handle_http_error(request: Request, error: StarletteHTTPException) -> JSONResponse:
    code = _HTTP_CODES.get(error.status_code, _GENERIC_HTTP_CODE)
    # Keep protocol headers such as ``Allow`` on a 405, which RFC 9110 requires.
    headers = dict(error.headers or {})
    if error.status_code == HTTPStatus.METHOD_NOT_ALLOWED:
        headers["Allow"] = _allowed_methods(request)
    return build_problem_response(
        status=error.status_code,
        code=code,
        correlation_id=_correlation_id_of(request),
        headers=headers,
    )


def _allowed_methods(request: Request) -> str:
    """Every method the path supports, across all of its routes.

    FastAPI registers one route per method, and Starlette's 405 lists only the
    methods of the first route matching the path, so ``GET /profile`` would hide
    ``PATCH``. RFC 9110 section 15.5.6 asks for the full set, so each method is
    tried against the router.
    """
    allowed = [
        method
        for method in _HTTP_METHODS
        if any(
            route.matches({**request.scope, "method": method})[0] is Match.FULL
            for route in request.app.router.routes
        )
    ]
    return ", ".join(allowed)


async def _handle_validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    field_errors = [
        FieldError(
            location=[str(part) for part in item.get("loc", ())],
            message=str(item.get("msg", "")),
            type=str(item.get("type", "")),
        )
        for item in error.errors()
    ]
    return build_problem_response(
        status=HTTPStatus.UNPROCESSABLE_ENTITY,
        code=VALIDATION_FAILED_CODE,
        correlation_id=_correlation_id_of(request),
        errors=field_errors,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Install the mapping for deliberate errors, HTTP errors and validation errors.

    Starlette types every handler as taking ``Exception`` but dispatches by the
    registered class, so each handler is declared with the type it really gets.
    """
    app.add_exception_handler(FinBotError, cast("ExceptionHandler", _handle_finbot_error))
    app.add_exception_handler(StarletteHTTPException, cast("ExceptionHandler", _handle_http_error))
    app.add_exception_handler(
        RequestValidationError, cast("ExceptionHandler", _handle_validation_error)
    )


class UnhandledErrorMiddleware:
    """Last line of defence: an unexpected exception becomes a 500 problem, not a trace.

    Implemented as middleware rather than an ``Exception`` handler because
    Starlette re-raises after running such a handler and runs it outside the
    correlation-id middleware, which would lose the id the client needs to
    report the failure.
    """

    def __init__(self, app: ASGIApp) -> None:
        """Wrap the downstream ASGI application."""
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Pass through, converting an escaped exception into a problem response."""
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        response_started = False

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self._app(scope, receive, tracking_send)
        except Exception as error:
            # Type and frame locations only: messages from deep code may carry user data.
            _logger.error(  # noqa: TRY400 - .exception() would render the message
                "unhandled_error", error_type=type(error).__name__, stack=describe_stack(error)
            )
            if response_started:
                raise
            state: dict[str, Any] = scope.get("state", {})
            correlation_id = state.get(CORRELATION_ID_KEY)
            response = build_problem_response(
                status=HTTPStatus.INTERNAL_SERVER_ERROR,
                code=INTERNAL_ERROR_CODE,
                correlation_id=correlation_id if isinstance(correlation_id, str) else None,
            )
            await response(scope, receive, send)
