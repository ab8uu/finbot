"""Generates the correlation id at the gateway and threads it through the request.

Written as pure ASGI rather than ``BaseHTTPMiddleware`` because the latter runs
the endpoint in a separate task, which breaks context-variable propagation -
and the correlation id travels in a context variable.
"""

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

CORRELATION_ID_HEADER = "X-Correlation-ID"
# A client-supplied id is reused only if it is plainly an identifier; anything
# else is replaced, so a header can never inject text into the logs.
_ACCEPTED_CORRELATION_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")
_MS_PER_SECOND = 1000.0

_logger = get_logger(__name__)


def resolve_correlation_id(supplied: str | None) -> str:
    """Reuse a well-formed client id so traces join up across services; otherwise mint one."""
    if supplied is not None and _ACCEPTED_CORRELATION_ID.fullmatch(supplied):
        return supplied
    return str(uuid.uuid4())


class CorrelationIdMiddleware:
    """Binds the id to logs and request state, and returns it in a response header."""

    def __init__(self, app: ASGIApp) -> None:
        """Wrap the downstream ASGI application."""
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Resolve the id, run the request in its log context, then clear the context."""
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
            # Method and path only: query strings may carry user data.
            _logger.info(
                "request_completed",
                method=scope.get("method"),
                path=scope.get("path"),
                status=status_code,
                duration_ms=round((time.perf_counter() - started) * _MS_PER_SECOND, 2),
            )
            clear_log_context()


def _header_value(scope: Scope, name: str) -> str | None:
    wanted = name.lower().encode("latin-1")
    for key, value in scope.get("headers", []):
        if key == wanted:
            decoded: str = value.decode("latin-1")
            return decoded
    return None
