"""Turns any async reachability check into an ``IHealthProbe`` that never raises.

Timeout handling and failure reporting live here, once, instead of being
re-implemented in each store check - and this is the part that can be unit
tested without a single container running.
"""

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
    """Runs one store check under a deadline and reports UP or DOWN."""

    def __init__(self, name: str, check: StoreCheck, timeout_seconds: float) -> None:
        """Wrap ``check``, which must raise on failure and return None on success."""
        self._name = name
        self._check = check
        self._timeout_seconds = timeout_seconds

    @property
    def name(self) -> str:
        """Identifier of the dependency this probe watches."""
        return self._name

    async def check(self) -> ProbeResult:
        """Run the check; any failure becomes DOWN with a detail that leaks no secrets.

        The exception type is logged for operators, but the response carries only
        a fixed phrase: driver messages often echo the connection string.
        """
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
