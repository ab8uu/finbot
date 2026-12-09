from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class ProbeStatus(StrEnum):
    UP = "up"
    DOWN = "down"


@dataclass(frozen=True, slots=True)
class ProbeResult:
    name: str
    status: ProbeStatus
    latency_ms: float
    detail: str | None = None


class IHealthProbe(Protocol):
    @property
    def name(self) -> str: ...

    async def check(self) -> ProbeResult: ...
