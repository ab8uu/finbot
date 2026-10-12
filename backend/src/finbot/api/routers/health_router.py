"""Liveness and readiness endpoints.

Liveness answers "is the process up" and touches nothing, so an orchestrator
never restarts the API because the database blinked. Readiness answers "can
this instance serve requests" and checks every store the use cases depend on.
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from enum import StrEnum
from http import HTTPStatus
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from finbot.api.dependencies import get_health_probes
from finbot.interfaces.health_probe import IHealthProbe, ProbeStatus

router = APIRouter(prefix="/health", tags=["health"])


class ReadinessStatus(StrEnum):
    """Aggregate readiness: ready only when every dependency is up."""

    READY = "ready"
    NOT_READY = "not_ready"


class LivenessResponse(BaseModel):
    """The process is running."""

    status: Literal["ok"] = "ok"


class DependencyHealthResponse(BaseModel):
    """Reachability of one backing store."""

    name: str
    status: ProbeStatus
    latency_ms: float
    detail: str | None = None


class ReadinessResponse(BaseModel):
    """Reachability of every store, with the aggregate verdict."""

    status: ReadinessStatus
    dependencies: list[DependencyHealthResponse]


@router.get("/live", response_model=LivenessResponse)
async def read_liveness() -> LivenessResponse:
    """Report that the process is alive."""
    return LivenessResponse()


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses={HTTPStatus.SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
)
async def read_readiness(
    response: Response,
    probes: Annotated[Sequence[IHealthProbe], Depends(get_health_probes)],
) -> ReadinessResponse:
    """Check every store concurrently; answer 503 if any is down."""
    results = await asyncio.gather(*(probe.check() for probe in probes))
    dependencies = [
        DependencyHealthResponse(
            name=result.name,
            status=result.status,
            latency_ms=result.latency_ms,
            detail=result.detail,
        )
        for result in results
    ]
    is_ready = all(result.status is ProbeStatus.UP for result in results)
    if not is_ready:
        response.status_code = HTTPStatus.SERVICE_UNAVAILABLE
    status = ReadinessStatus.READY if is_ready else ReadinessStatus.NOT_READY
    return ReadinessResponse(status=status, dependencies=dependencies)
