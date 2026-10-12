"""Contract for checking that a backing store is reachable.

The readiness endpoint depends on this protocol rather than on Postgres, Redis,
Qdrant or Neo4j clients, so the gateway stays free of store drivers and the
endpoint can be tested with fakes.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class ProbeStatus(StrEnum):
    """Outcome of a single reachability check."""

    UP = "up"
    DOWN = "down"


@dataclass(frozen=True, slots=True)
class ProbeResult:
    """What one probe found. ``detail`` is safe to show: it never holds a DSN or secret."""

    name: str
    status: ProbeStatus
    latency_ms: float
    detail: str | None = None


class IHealthProbe(Protocol):
    """Checks one dependency. Implementations must never raise; they report DOWN."""

    @property
    def name(self) -> str:
        """Stable identifier of the dependency, e.g. ``postgres``."""
        ...

    async def check(self) -> ProbeResult:
        """Return UP or DOWN within the probe's own timeout."""
        ...
