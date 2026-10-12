"""Structured logging configuration.

Every log line is a structured event carrying the request's ``correlation_id``,
bound once at the gateway through structlog's context variables, so one id
traces a request end to end - through the worker as well, once jobs exist.

Rendering is JSON outside development. Callers must never pass PII, passwords,
tokens or document content as event fields; that rule is enforced by tests on
the code paths that handle such data, not by a filter here, because a filter
that guesses at PII gives false confidence.
"""

from __future__ import annotations

import logging
import sys
import traceback
from typing import Any

import structlog

CORRELATION_ID_KEY = "correlation_id"
# HTTP client libraries log every request URL at INFO, query string included.
# Outbound URLs can carry user data, so these loggers only speak on warnings.
_URL_LOGGING_LIBRARIES = ("httpx", "httpx2", "httpcore", "httpcore2")
# ARQ logs every job's arguments at INFO when the job starts; email jobs carry
# the recipient's address, so ARQ only speaks on warnings.
_JOB_ARGUMENT_LOGGERS = ("arq.worker",)
# uvicorn installs its own handlers; route them through ours so every line is
# structured and carries the correlation id.
_UVICORN_LOGGERS = ("uvicorn", "uvicorn.error")
# uvicorn's access log prints the full URL including the query string. The
# gateway's request_completed event replaces it, without the query string.
_UVICORN_ACCESS_LOGGER = "uvicorn.access"


class _CurrentStdoutHandler(logging.StreamHandler):  # type: ignore[type-arg]
    """Writes to whatever ``sys.stdout`` is at emit time, not at configuration time.

    Process managers and test runners replace ``sys.stdout``; a handler that
    captured the original stream would silently write to a stale one.
    """

    def emit(self, record: logging.LogRecord) -> None:
        """Re-resolve the stream, then emit as usual."""
        self.stream = sys.stdout
        super().emit(record)


def configure_logging(*, level: str, renders_json: bool) -> None:
    """Configure structlog and route stdlib logging (uvicorn, sqlalchemy) through it."""
    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
    ]
    renderer: structlog.types.Processor = (
        structlog.processors.JSONRenderer()
        if renders_json
        else structlog.dev.ConsoleRenderer(colors=False)
    )
    structlog.configure(
        processors=[*shared_processors, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=False,
    )
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared_processors,
        processors=[structlog.stdlib.ProcessorFormatter.remove_processors_meta, renderer],
    )
    handler = _CurrentStdoutHandler()
    handler.setFormatter(formatter)
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    for library in (*_URL_LOGGING_LIBRARIES, *_JOB_ARGUMENT_LOGGERS):
        logging.getLogger(library).setLevel(logging.WARNING)
    for name in _UVICORN_LOGGERS:
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers = []
        uvicorn_logger.propagate = True
    logging.getLogger(_UVICORN_ACCESS_LOGGER).disabled = True


def describe_stack(error: BaseException) -> list[str]:
    """Where an exception travelled - file, line and function only, never its message.

    A full traceback renders the exception message, which can carry user data
    (an email in a ValueError, say). Frame locations are enough to find the bug.
    """
    return [
        f"{frame.filename}:{frame.lineno} in {frame.name}"
        for frame in traceback.extract_tb(error.__traceback__)
    ]


def bind_correlation_id(correlation_id: str) -> None:
    """Attach the id to every log line emitted in the current context."""
    structlog.contextvars.bind_contextvars(**{CORRELATION_ID_KEY: correlation_id})


def clear_log_context() -> None:
    """Drop request-scoped context so it cannot leak into the next request."""
    structlog.contextvars.clear_contextvars()


def get_logger(name: str, **initial_values: Any) -> structlog.stdlib.BoundLogger:  # noqa: ANN401
    """Return a named structured logger; the only logging entry point in the codebase."""
    logger: structlog.stdlib.BoundLogger = structlog.get_logger(name, **initial_values)
    return logger
