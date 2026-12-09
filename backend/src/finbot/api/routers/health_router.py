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
    READY = "ready"
    NOT_READY = "not_ready"


class LivenessResponse(BaseModel):
    status: Literal["ok"] = "ok"


class DependencyHealthResponse(BaseModel):
    name: str
    status: ProbeStatus
    latency_ms: float
    detail: str | None = None


class ReadinessResponse(BaseModel):
    status: ReadinessStatus
    dependencies: list[DependencyHealthResponse]


@router.get("/live", response_model=LivenessResponse)
async def read_liveness() -> LivenessResponse:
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
