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
_BEARER_CHALLENGE = {"WWW-Authenticate": 'Bearer error="invalid_token"'}

_logger = get_logger(__name__)


class FieldError(BaseModel):
    location: list[str]
    message: str
    type: str
    row: int | None = None
    column: int | None = None


class ProblemDetail(BaseModel):
    type: str
    title: str
    status: int
    code: str
    correlation_id: str | None = None
    errors: list[FieldError] | None = None


def problem_responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    return {
        status: {"model": ProblemDetail, "description": HTTPStatus(status).phrase}
        for status in statuses
    }


def use_problem_media_type(openapi_schema: dict[str, Any]) -> dict[str, Any]:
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
    app.add_exception_handler(FinBotError, cast("ExceptionHandler", _handle_finbot_error))
    app.add_exception_handler(StarletteHTTPException, cast("ExceptionHandler", _handle_http_error))
    app.add_exception_handler(
        RequestValidationError, cast("ExceptionHandler", _handle_validation_error)
    )


class UnhandledErrorMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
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
            _logger.error(  # noqa: TRY400 - .exception() would render the message
                "unhandled_error", error_type=type(error).__name__, frames=describe_stack(error)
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
