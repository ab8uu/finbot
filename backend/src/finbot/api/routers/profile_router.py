"""UC-03 Manage Profile and Consent: the signed-in user's own account only.

There is no user id in any path: every operation acts on the bearer of the
access token, so one user can never address another's profile.
"""

from __future__ import annotations

from http import HTTPStatus

from fastapi import APIRouter, Response

from finbot.api.dependencies import CurrentUser, Services, VerifiedUser
from finbot.api.errors import problem_responses
from finbot.api.schemas.accounts import (
    AccountResponse,
    ConsentWithdrawalRequest,
    PasswordChangeRequest,
    ProfileUpdateRequest,
    SessionResponse,
    WithdrawalImpactResponse,
)
from finbot.api.session_cookie import set_refresh_cookie
from finbot.application.profile_service import ProfileUpdate

router = APIRouter(prefix="/profile", tags=["profile"])

_UNAVAILABLE = HTTPStatus.SERVICE_UNAVAILABLE
_MALFORMED = HTTPStatus.BAD_REQUEST  # a body that is not valid UTF-8 JSON at all
_INVALID = HTTPStatus.UNPROCESSABLE_ENTITY
_UNAUTHORIZED = HTTPStatus.UNAUTHORIZED
_UNVERIFIED = HTTPStatus.FORBIDDEN


@router.get("", responses=problem_responses(_UNAUTHORIZED, _UNAVAILABLE))
async def read_profile(user: CurrentUser) -> AccountResponse:
    """UC-03 step 2: the current account details and consent status."""
    return AccountResponse.of(user)


@router.patch("", responses=problem_responses(_MALFORMED, _UNAUTHORIZED, _INVALID, _UNAVAILABLE))
async def update_profile(
    body: ProfileUpdateRequest, user: CurrentUser, services: Services
) -> AccountResponse:
    """UC-03 A3: change the name and/or email. A new email must be confirmed again."""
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
    """UC-03 A3.3: every other session ends; this one continues with fresh tokens."""
    session = await services.profile.change_password(
        user.user_id, body.current_password, body.new_password
    )
    set_refresh_cookie(response, session.refresh_token, services.refresh_cookie)
    return SessionResponse.of(session)


@router.get("/consent/withdrawal-impact", responses=problem_responses(_UNAUTHORIZED, _UNAVAILABLE))
async def read_withdrawal_impact(user: CurrentUser, services: Services) -> WithdrawalImpactResponse:
    """UC-03 A2: what withdrawing consent would do, to show before asking for confirmation."""
    return WithdrawalImpactResponse.of(await services.consent.describe_withdrawal(user.user_id))


@router.post(
    "/consent-grants", responses=problem_responses(_UNAUTHORIZED, _UNVERIFIED, _UNAVAILABLE)
)
async def grant_consent(user: VerifiedUser, services: Services) -> AccountResponse:
    """UC-03 A1.3: record consent to process financial documents. Needs a confirmed email."""
    return AccountResponse.of(await services.consent.grant(user.user_id))


@router.post(
    "/consent-withdrawals",
    responses=problem_responses(_MALFORMED, _UNAUTHORIZED, _INVALID, _UNAVAILABLE),
)
async def withdraw_consent(
    body: ConsentWithdrawalRequest, user: CurrentUser, services: Services
) -> AccountResponse:
    """UC-03 A2.3: withdraw consent; refused unless the consequences were confirmed (E2.3)."""
    updated = await services.consent.withdraw(
        user.user_id, consequences_confirmed=body.consequences_confirmed
    )
    return AccountResponse.of(updated)
