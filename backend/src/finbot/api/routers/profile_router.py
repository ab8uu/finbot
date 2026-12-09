from __future__ import annotations

from datetime import UTC, datetime
from http import HTTPStatus
from typing import Any

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse

from finbot.api.dependencies import CurrentUser, Documents, Services, Tax, VerifiedUser
from finbot.api.errors import problem_responses
from finbot.api.schemas.accounts import (
    AccountClosureRequest,
    AccountResponse,
    ActiveSessionsResponse,
    ConsentWithdrawalRequest,
    PasswordChangeRequest,
    ProfileUpdateRequest,
    SessionResponse,
    WithdrawalImpactResponse,
)
from finbot.api.schemas.documents import DocumentResponse
from finbot.api.schemas.tax import (
    CalculationSummaryResponse,
    ConversationSummaryResponse,
    QuestionResponse,
)
from finbot.api.session_cookie import clear_refresh_cookie, set_refresh_cookie
from finbot.application.profile_service import ProfileUpdate

router = APIRouter(prefix="/profile", tags=["profile"])

_UNAVAILABLE = HTTPStatus.SERVICE_UNAVAILABLE
_MALFORMED = HTTPStatus.BAD_REQUEST
_INVALID = HTTPStatus.UNPROCESSABLE_ENTITY
_UNAUTHORIZED = HTTPStatus.UNAUTHORIZED
_UNVERIFIED = HTTPStatus.FORBIDDEN
_FORBIDDEN = HTTPStatus.FORBIDDEN


@router.get("", responses=problem_responses(_UNAUTHORIZED, _UNAVAILABLE))
async def read_profile(user: CurrentUser) -> AccountResponse:
    return AccountResponse.of(user)


@router.patch("", responses=problem_responses(_MALFORMED, _UNAUTHORIZED, _INVALID, _UNAVAILABLE))
async def update_profile(
    body: ProfileUpdateRequest, user: CurrentUser, services: Services
) -> AccountResponse:
    updated = await services.profile.update_profile(
        user.user_id,
        ProfileUpdate(
            full_name=body.full_name, email=body.email, current_password=body.current_password
        ),
    )
    return AccountResponse.of(updated)


@router.put(
    "/password", responses=problem_responses(_MALFORMED, _UNAUTHORIZED, _INVALID, _UNAVAILABLE)
)
async def change_password(
    body: PasswordChangeRequest, user: CurrentUser, services: Services, response: Response
) -> SessionResponse:
    session = await services.profile.change_password(
        user.user_id, body.current_password, body.new_password
    )
    set_refresh_cookie(response, session.refresh_token, services.refresh_cookie)
    return SessionResponse.of(session)


@router.get("/consent/withdrawal-impact", responses=problem_responses(_UNAUTHORIZED, _UNAVAILABLE))
async def read_withdrawal_impact(user: CurrentUser, services: Services) -> WithdrawalImpactResponse:
    return WithdrawalImpactResponse.of(await services.consent.describe_withdrawal(user.user_id))


@router.post(
    "/consent-grants", responses=problem_responses(_UNAUTHORIZED, _UNVERIFIED, _UNAVAILABLE)
)
async def grant_consent(user: VerifiedUser, services: Services) -> AccountResponse:
    return AccountResponse.of(await services.consent.grant(user.user_id))


@router.post(
    "/consent-withdrawals",
    responses=problem_responses(_MALFORMED, _UNAUTHORIZED, _INVALID, _UNAVAILABLE),
)
async def withdraw_consent(
    body: ConsentWithdrawalRequest, user: CurrentUser, services: Services
) -> AccountResponse:
    updated = await services.consent.withdraw(
        user.user_id, consequences_confirmed=body.consequences_confirmed
    )
    return AccountResponse.of(updated)


@router.get("/sessions", responses=problem_responses(_UNAUTHORIZED, _UNAVAILABLE))
async def read_sessions(user: CurrentUser, services: Services) -> ActiveSessionsResponse:
    return ActiveSessionsResponse(active=await services.profile.active_session_count(user.user_id))


@router.post("/sessions/sign-out-others", responses=problem_responses(_UNAUTHORIZED, _UNAVAILABLE))
async def sign_out_other_devices(
    user: CurrentUser, services: Services, response: Response
) -> SessionResponse:
    session, _ = await services.profile.sign_out_other_devices(user.user_id)
    set_refresh_cookie(response, session.refresh_token, services.refresh_cookie)
    return SessionResponse.of(session)


@router.get("/export", responses=problem_responses(_UNAUTHORIZED, _UNAVAILABLE))
async def export_data(user: CurrentUser, tax: Tax, documents: Documents) -> JSONResponse:
    conversations: list[dict[str, Any]] = []
    for summary in await tax.conversations.history(user.user_id):
        views = await tax.questions.conversation(user.user_id, summary.conversation_id)
        conversations.append(
            {
                **ConversationSummaryResponse.of(summary).model_dump(mode="json"),
                "questions": [QuestionResponse.of_view(v).model_dump(mode="json") for v in views],
            }
        )
    body = {
        "exported_at": datetime.now(UTC).isoformat(),
        "account": AccountResponse.of(user).model_dump(mode="json"),
        "conversations": conversations,
        "documents": [
            DocumentResponse.of(d).model_dump(mode="json")
            for d in await documents.queries.list_documents(user.user_id)
        ],
        "calculations": [
            CalculationSummaryResponse.of(c).model_dump(mode="json")
            for c in await tax.calculations.recent(user.user_id)
        ],
    }
    stamp = datetime.now(UTC).strftime("%Y-%m-%d")
    return JSONResponse(
        body,
        headers={
            "Content-Disposition": f'attachment; filename="finbot-data-{stamp}.json"',
            "Cache-Control": "no-store",
        },
    )


@router.post(
    "/closure",
    status_code=HTTPStatus.NO_CONTENT,
    responses=problem_responses(_MALFORMED, _UNAUTHORIZED, _FORBIDDEN, _INVALID, _UNAVAILABLE),
)
async def close_account(
    body: AccountClosureRequest, user: CurrentUser, services: Services, response: Response
) -> None:
    await services.closure.close(
        user.user_id, current_password=body.current_password, confirmed=body.confirmed
    )
    clear_refresh_cookie(response, services.refresh_cookie)
