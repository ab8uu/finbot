"""UC-01 Register Account and UC-02 Log In.

Every response that could reveal whether an email has an account is the same
for both cases: registration and reset requests always answer 202 Accepted,
and a failed sign-in is always the same 401. Throttled per client address.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Request, Response

from finbot.api.account_services import AccountServices
from finbot.api.dependencies import CurrentUser, Services, rate_limited
from finbot.api.errors import problem_responses
from finbot.api.schemas.accounts import (
    EmailVerificationRequest,
    LoginRequest,
    PasswordResetConfirmation,
    PasswordResetRequest,
    RegistrationRequest,
    SessionResponse,
)
from finbot.api.session_cookie import (
    REFRESH_COOKIE_NAME,
    clear_refresh_cookie,
    set_refresh_cookie,
)
from finbot.application.registration_service import RegisterCommand
from finbot.domain.exceptions import FieldValidationError, InvalidTokenError

router = APIRouter(prefix="/auth", tags=["auth"])

RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE_NAME)]

_UNAVAILABLE = HTTPStatus.SERVICE_UNAVAILABLE
_MALFORMED = HTTPStatus.BAD_REQUEST  # a body that is not valid UTF-8 JSON at all
_THROTTLED = HTTPStatus.TOO_MANY_REQUESTS
_INVALID = HTTPStatus.UNPROCESSABLE_ENTITY
_UNAUTHORIZED = HTTPStatus.UNAUTHORIZED


@router.post(
    "/registrations",
    status_code=HTTPStatus.ACCEPTED,
    response_class=Response,
    dependencies=[Depends(rate_limited("registration"))],
    responses=problem_responses(_MALFORMED, _INVALID, _THROTTLED, _UNAVAILABLE),
)
async def register(body: RegistrationRequest, services: Services, request: Request) -> Response:
    """UC-01: create an account and email a confirmation link.

    Answers 202 whether or not the email already has an account (A1.3); the
    owner of an existing account is emailed instead.
    """
    await _human(services, body.captcha_token, request)
    await services.registration.register(
        RegisterCommand(
            full_name=body.full_name, email=body.email, password=body.password, role=body.role
        )
    )
    return Response(status_code=HTTPStatus.ACCEPTED)


@router.post(
    "/email-verifications",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    dependencies=[Depends(rate_limited("email-verification"))],
    responses=problem_responses(_MALFORMED, _INVALID, _THROTTLED, _UNAVAILABLE),
)
async def verify_email(body: EmailVerificationRequest, services: Services) -> Response:
    """UC-01: confirm the address with the token from the emailed link."""
    await services.registration.confirm_email(body.token)
    return Response(status_code=HTTPStatus.NO_CONTENT)


@router.post(
    "/verification-emails",
    status_code=HTTPStatus.ACCEPTED,
    response_class=Response,
    dependencies=[Depends(rate_limited("verification-email"))],
    responses=problem_responses(_UNAUTHORIZED, _THROTTLED, _UNAVAILABLE),
)
async def resend_verification_email(user: CurrentUser, services: Services) -> Response:
    """UC-02 A3.3: send a fresh confirmation link; earlier links stop working."""
    await services.registration.resend_verification(user.user_id)
    return Response(status_code=HTTPStatus.ACCEPTED)


@router.post(
    "/sessions",
    status_code=HTTPStatus.CREATED,
    dependencies=[Depends(rate_limited("login"))],
    responses=problem_responses(_MALFORMED, _UNAUTHORIZED, _INVALID, _THROTTLED, _UNAVAILABLE),
)
async def log_in(
    body: LoginRequest, services: Services, request: Request, response: Response
) -> SessionResponse:
    """UC-02: sign in. The refresh token is set as an httpOnly cookie, never returned."""
    await _human(services, body.captcha_token, request)
    session = await services.authentication.login(body.email, body.password)
    set_refresh_cookie(response, session.refresh_token, services.refresh_cookie)
    return SessionResponse.of(session)


@router.post("/tokens", responses=problem_responses(_UNAUTHORIZED, _UNAVAILABLE))
async def refresh_session(
    services: Services, response: Response, refresh_token: RefreshCookie = None
) -> SessionResponse:
    """UC-02 A2.1: exchange the refresh cookie for a new access token and a rotated cookie."""
    if refresh_token is None:
        raise InvalidTokenError("missing refresh cookie")
    session = await services.authentication.refresh(refresh_token)
    set_refresh_cookie(response, session.refresh_token, services.refresh_cookie)
    return SessionResponse.of(session)


@router.delete(
    "/sessions/current",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    responses=problem_responses(_UNAVAILABLE),
)
async def log_out(services: Services, refresh_token: RefreshCookie = None) -> Response:
    """UC-02: end this session. Succeeds even if the session had already ended."""
    await services.authentication.logout(refresh_token)
    response = Response(status_code=HTTPStatus.NO_CONTENT)
    clear_refresh_cookie(response, services.refresh_cookie)
    return response


@router.post(
    "/password-resets",
    status_code=HTTPStatus.ACCEPTED,
    response_class=Response,
    dependencies=[Depends(rate_limited("password-reset"))],
    responses=problem_responses(_MALFORMED, _INVALID, _THROTTLED, _UNAVAILABLE),
)
async def request_password_reset(body: PasswordResetRequest, services: Services) -> Response:
    """UC-02 A1.2: email a reset link. Answers 202 whether or not the account exists."""
    await services.password_reset.request_reset(body.email)
    return Response(status_code=HTTPStatus.ACCEPTED)


@router.post(
    "/password-resets/confirmation",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
    dependencies=[Depends(rate_limited("password-reset-confirmation"))],
    responses=problem_responses(_MALFORMED, _INVALID, _THROTTLED, _UNAVAILABLE),
)
async def confirm_password_reset(body: PasswordResetConfirmation, services: Services) -> Response:
    """UC-02 A1.2: set a new password with the emailed token. Every session ends."""
    await services.password_reset.reset_password(body.token, body.new_password)
    return Response(status_code=HTTPStatus.NO_CONTENT)


async def _human(services: AccountServices, token: str | None, request: Request) -> None:
    """Refuse a sign-up or sign-in whose "I'm not a robot" box was not ticked."""
    client_ip = request.client.host if request.client is not None else None
    if not await services.human_check.passed(token, client_ip):
        raise FieldValidationError("captcha_token", ["captcha_failed"])
