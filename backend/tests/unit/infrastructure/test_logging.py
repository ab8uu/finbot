from __future__ import annotations

import json
import logging
from collections.abc import Iterator

import pytest

from finbot.infrastructure.logging import (
    bind_correlation_id,
    clear_log_context,
    configure_logging,
    describe_stack,
    get_logger,
)


@pytest.fixture(autouse=True)
def _clean_context() -> Iterator[None]:
    clear_log_context()
    yield
    clear_log_context()


def _last_json_line(captured: str) -> dict[str, object]:
    lines = [line for line in captured.splitlines() if line.strip()]
    parsed: dict[str, object] = json.loads(lines[-1])
    return parsed


def test_structlog_event_renders_as_json(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="INFO", renders_json=True)

    get_logger("test").info("something_happened", count=3)

    record = _last_json_line(capsys.readouterr().out)
    assert record["event"] == "something_happened"


def test_bound_correlation_id_appears_on_every_line(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="INFO", renders_json=True)
    bind_correlation_id("abc12345-trace")

    get_logger("test").info("first")

    record = _last_json_line(capsys.readouterr().out)
    assert record["correlation_id"] == "abc12345-trace"


def test_cleared_context_drops_correlation_id(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="INFO", renders_json=True)
    bind_correlation_id("abc12345-trace")
    clear_log_context()

    get_logger("test").info("after_clear")

    record = _last_json_line(capsys.readouterr().out)
    assert "correlation_id" not in record


def test_stdlib_logging_is_rendered_through_structlog(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="INFO", renders_json=True)
    bind_correlation_id("stdlib-trace-1")

    logging.getLogger("uvicorn.error").info("from stdlib")

    record = _last_json_line(capsys.readouterr().out)
    assert record["correlation_id"] == "stdlib-trace-1"


def test_events_below_configured_level_are_dropped(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="WARNING", renders_json=True)

    get_logger("test").info("too_quiet")

    assert "too_quiet" not in capsys.readouterr().out


def _raise_with_pii() -> None:
    raise ValueError("bad email someone@example.test")


def test_describe_stack_names_the_failing_function() -> None:
    try:
        _raise_with_pii()
    except ValueError as error:
        stack = describe_stack(error)

    assert stack[-1].endswith("in _raise_with_pii")


def test_describe_stack_never_contains_the_exception_message() -> None:
    try:
        _raise_with_pii()
    except ValueError as error:
        stack = describe_stack(error)

    assert not any("someone@example.test" in frame for frame in stack)


def test_job_arguments_logged_by_arq_are_suppressed(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging(level="DEBUG", renders_json=True)

    logging.getLogger("arq.worker").info("send_transactional_email(areeb@example.com)")

    assert "areeb@example.com" not in capsys.readouterr().out


def test_uvicorn_access_log_is_disabled() -> None:
    configure_logging(level="INFO", renders_json=True)

    assert logging.getLogger("uvicorn.access").disabled is True


def test_uvicorn_error_log_is_rendered_as_json(capsys: pytest.CaptureFixture[str]) -> None:
    logging.getLogger("uvicorn.error").handlers = [logging.StreamHandler()]
    configure_logging(level="INFO", renders_json=True)

    logging.getLogger("uvicorn.error").info("server started")

    record = _last_json_line(capsys.readouterr().out)
    assert record["event"] == "server started"


def test_an_unhandled_error_log_renders_in_the_development_console(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The console renderer reserves ``stack`` for a string; frame lists go under ``frames``."""
    configure_logging(level="INFO", renders_json=False)
    try:
        raise ValueError("boom")  # noqa: TRY301
    except ValueError as error:
        get_logger("test").error(
            "unhandled_error", error_type="ValueError", frames=describe_stack(error)
        )

    captured = capsys.readouterr()
    assert "unhandled_error" in captured.out
    assert "Traceback" not in captured.err
