"""UC-08 Run Reconciliation and UC-09 View & Resolve Discrepancies.

Requesting a run answers 202 at once: the comparison runs in the worker, and
the client polls the run until it completes, which is the in-app
notification of UC-08 step 10. A finding decision is a plain call to an
application service (brief section 2). Every path is the signed-in user's
own; anyone else's run or finding answers exactly like a missing one.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Path

from finbot.api.dependencies import CurrentUser, Reconciliation
from finbot.api.errors import problem_responses
from finbot.api.schemas.reconciliation import (
    AcceptRequest,
    FindingDetailResponse,
    FindingResponse,
    RerunRequest,
    ResolveRequest,
    RunReportResponse,
    RunRequest,
    RunResponse,
)
from finbot.application.finding_service import RecordCorrection

router = APIRouter(tags=["reconciliation"])

_UNAUTHORIZED = HTTPStatus.UNAUTHORIZED
_NO_CONSENT = HTTPStatus.FORBIDDEN
_NOT_FOUND = HTTPStatus.NOT_FOUND
_WRONG_STATE = HTTPStatus.CONFLICT
_INVALID = HTTPStatus.UNPROCESSABLE_ENTITY
_MALFORMED = HTTPStatus.BAD_REQUEST
_UNAVAILABLE = HTTPStatus.SERVICE_UNAVAILABLE

RunId = Annotated[UUID, Path(description="The run's id")]
FindingId = Annotated[UUID, Path(description="The finding's id")]


@router.post(
    "/reconciliation-runs",
    status_code=HTTPStatus.ACCEPTED,
    responses=problem_responses(_MALFORMED, _UNAUTHORIZED, _NO_CONSENT, _INVALID, _UNAVAILABLE),
)
async def request_run(body: RunRequest, user: CurrentUser, services: Reconciliation) -> RunResponse:
    """UC-08 step 3: compare the chosen certificates with the chosen record sets."""
    run = await services.runs.request_run(
        user.user_id, body.document_ids, body.import_ids, body.thresholds.to_thresholds()
    )
    return RunResponse.of(run)


@router.get("/reconciliation-runs", responses=problem_responses(_UNAUTHORIZED, _UNAVAILABLE))
async def list_runs(user: CurrentUser, services: Reconciliation) -> list[RunResponse]:
    """The user's runs, newest first."""
    return [RunResponse.of(run) for run in await services.runs.list_runs(user.user_id)]


@router.get(
    "/reconciliation-runs/{run_id}",
    responses=problem_responses(_UNAUTHORIZED, _NOT_FOUND, _UNAVAILABLE),
)
async def get_report(
    run_id: RunId, user: CurrentUser, services: Reconciliation
) -> RunReportResponse:
    """UC-08 step 11 and UC-09 step 1: the run and its report, findings most severe first."""
    return RunReportResponse.of(await services.queries.report(user.user_id, run_id))


@router.post(
    "/reconciliation-runs/{run_id}/reruns",
    status_code=HTTPStatus.ACCEPTED,
    responses=problem_responses(
        _MALFORMED, _UNAUTHORIZED, _NO_CONSENT, _NOT_FOUND, _INVALID, _UNAVAILABLE
    ),
)
async def rerun(
    run_id: RunId, body: RerunRequest, user: CurrentUser, services: Reconciliation
) -> RunResponse:
    """A2.11: the same choice with new thresholds, as a new run; the old report stays."""
    run = await services.runs.rerun(user.user_id, run_id, body.thresholds.to_thresholds())
    return RunResponse.of(run)


@router.get(
    "/findings/{finding_id}", responses=problem_responses(_UNAUTHORIZED, _NOT_FOUND, _UNAVAILABLE)
)
async def get_finding(
    finding_id: FindingId, user: CurrentUser, services: Reconciliation
) -> FindingDetailResponse:
    """UC-09 steps 2-3: the records side by side with the certificate, and why."""
    return FindingDetailResponse.of(await services.queries.finding(user.user_id, finding_id))


@router.post(
    "/findings/{finding_id}/acceptance",
    responses=problem_responses(
        _MALFORMED, _UNAUTHORIZED, _NOT_FOUND, _WRONG_STATE, _INVALID, _UNAVAILABLE
    ),
)
async def accept_finding(
    finding_id: FindingId, body: AcceptRequest, user: CurrentUser, services: Reconciliation
) -> FindingResponse:
    """UC-09 step 6: the difference is expected, for the reason given."""
    return FindingResponse.of(await services.findings.accept(user.user_id, finding_id, body.reason))


@router.post(
    "/findings/{finding_id}/escalation",
    responses=problem_responses(_UNAUTHORIZED, _NOT_FOUND, _WRONG_STATE, _UNAVAILABLE),
)
async def escalate_finding(
    finding_id: FindingId, user: CurrentUser, services: Reconciliation
) -> FindingResponse:
    """UC-09 step 7 and E2.7: ESCALATED with its case summary; no case is created."""
    return FindingResponse.of(await services.findings.escalate(user.user_id, finding_id))


@router.post(
    "/findings/{finding_id}/resolution",
    responses=problem_responses(
        _MALFORMED, _UNAUTHORIZED, _NOT_FOUND, _WRONG_STATE, _INVALID, _UNAVAILABLE
    ),
)
async def resolve_finding(
    finding_id: FindingId, body: ResolveRequest, user: CurrentUser, services: Reconciliation
) -> FindingResponse:
    """UC-09 step 5: correct the record; only this finding is re-checked (A2.5)."""
    correction = RecordCorrection(body.record_id, amount=body.amount, remove=body.remove)
    return FindingResponse.of(await services.findings.resolve(user.user_id, finding_id, correction))
