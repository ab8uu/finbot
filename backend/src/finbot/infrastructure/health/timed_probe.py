from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

from finbot.infrastructure.logging import get_logger
from finbot.interfaces.health_probe import ProbeResult, ProbeStatus

_MS_PER_SECOND = 1000.0
TIMEOUT_DETAIL = "timed out"
UNREACHABLE_DETAIL = "unreachable"

StoreCheck = Callable[[], Awaitable[None]]

_logger = get_logger(__name__)


class TimedProbe:
    def __init__(self, name: str, check: StoreCheck, timeout_seconds: float) -> None:
        self._name = name
        self._check = check
        self._timeout_seconds = timeout_seconds

    @property
    def name(self) -> str:
        return self._name

    async def check(self) -> ProbeResult:
        started = time.perf_counter()
        try:
            await asyncio.wait_for(self._check(), timeout=self._timeout_seconds)
        except TimeoutError:
            return self._result(ProbeStatus.DOWN, started, TIMEOUT_DETAIL)
        except Exception as error:  # noqa: BLE001 - a probe must report, never raise
            _logger.warning(
                "health_probe_failed", probe=self._name, error_type=type(error).__name__
            )
            return self._result(ProbeStatus.DOWN, started, UNREACHABLE_DETAIL)
        return self._result(ProbeStatus.UP, started, None)

    def _result(self, status: ProbeStatus, started: float, detail: str | None) -> ProbeResult:
        latency_ms = round((time.perf_counter() - started) * _MS_PER_SECOND, 2)
        return ProbeResult(name=self._name, status=status, latency_ms=latency_ms, detail=detail)
