from __future__ import annotations

import asyncio

from finbot.infrastructure.health.timed_probe import (
    TIMEOUT_DETAIL,
    UNREACHABLE_DETAIL,
    TimedProbe,
)
from finbot.interfaces.health_probe import ProbeStatus

SHORT_TIMEOUT_SECONDS = 0.01


async def _succeeds() -> None:
    return None


async def _fails_with_dsn_in_message() -> None:
    raise ConnectionError("could not connect to postgresql://finbot:s3cret@db:5432")


async def _never_finishes() -> None:
    await asyncio.Event().wait()


async def test_check_successful_store_reports_up() -> None:
    probe = TimedProbe("postgres", _succeeds, timeout_seconds=1.0)

    result = await probe.check()

    assert result.status is ProbeStatus.UP


async def test_check_successful_store_has_no_detail() -> None:
    probe = TimedProbe("postgres", _succeeds, timeout_seconds=1.0)

    result = await probe.check()

    assert result.detail is None


async def test_check_failing_store_reports_down_as_unreachable() -> None:
    probe = TimedProbe("postgres", _fails_with_dsn_in_message, timeout_seconds=1.0)

    result = await probe.check()

    assert (result.status, result.detail) == (ProbeStatus.DOWN, UNREACHABLE_DETAIL)


async def test_check_failing_store_never_leaks_driver_message() -> None:
    probe = TimedProbe("postgres", _fails_with_dsn_in_message, timeout_seconds=1.0)

    result = await probe.check()

    assert "s3cret" not in (result.detail or "")


async def test_check_hanging_store_reports_down_as_timed_out() -> None:
    probe = TimedProbe("neo4j", _never_finishes, timeout_seconds=SHORT_TIMEOUT_SECONDS)

    result = await probe.check()

    assert (result.status, result.detail) == (ProbeStatus.DOWN, TIMEOUT_DETAIL)


async def test_check_result_carries_probe_name() -> None:
    probe = TimedProbe("qdrant", _succeeds, timeout_seconds=1.0)

    result = await probe.check()

    assert result.name == "qdrant"


async def test_check_latency_is_never_negative() -> None:
    probe = TimedProbe("redis", _succeeds, timeout_seconds=1.0)

    result = await probe.check()

    assert result.latency_ms >= 0
