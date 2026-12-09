from __future__ import annotations

import re
import time
import uuid
from typing import Any

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from finbot.infrastructure.logging import (
    CORRELATION_ID_KEY,
    bind_correlation_id,
    clear_log_context,
    get_logger,
)
from finbot.infrastructure.metrics import HTTP_REQUESTS, HTTP_SECONDS, UNMATCHED_ROUTE

CORRELATION_ID_HEADER = "X-Correlation-ID"
_ACCEPTED_CORRELATION_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")
_MS_PER_SECOND = 1000.0

_logger = get_logger(__name__)


def resolve_correlation_id(supplied: str | None) -> str:
    if supplied is not None and _ACCEPTED_CORRELATION_ID.fullmatch(supplied):
        return supplied
    return str(uuid.uuid4())


class CorrelationIdMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        supplied = _header_value(scope, CORRELATION_ID_HEADER)
        correlation_id = resolve_correlation_id(supplied)
        state: dict[str, Any] = scope.setdefault("state", {})
        state[CORRELATION_ID_KEY] = correlation_id
        bind_correlation_id(correlation_id)
        started = time.perf_counter()
        status_code = 0

        async def send_with_header(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                MutableHeaders(scope=message)[CORRELATION_ID_HEADER] = correlation_id
            await send(message)

        try:
            await self._app(scope, receive, send_with_header)
        finally:
            elapsed = time.perf_counter() - started
            _logger.info(
                "request_completed",
                method=scope.get("method"),
                path=scope.get("path"),
                status=status_code,
                duration_ms=round(elapsed * _MS_PER_SECOND, 2),
            )
            route = route_template(scope)
            method = str(scope.get("method", ""))
            HTTP_REQUESTS.labels(method, route, str(status_code)).inc()
            HTTP_SECONDS.labels(method, route).observe(elapsed)
            clear_log_context()


def route_template(scope: Scope) -> str:
    template = getattr(scope.get("route"), "path", None)
    if not isinstance(template, str):
        return UNMATCHED_ROUTE
    path_segments = str(scope.get("path", "")).strip("/").split("/")
    template_segments = template.strip("/").split("/")
    prefix = path_segments[: max(0, len(path_segments) - len(template_segments))]
    return "/" + "/".join([*prefix, *template_segments])


def _header_value(scope: Scope, name: str) -> str | None:
    wanted = name.lower().encode("latin-1")
    for key, value in scope.get("headers", []):
        if key == wanted:
            decoded: str = value.decode("latin-1")
            return decoded
    return None
