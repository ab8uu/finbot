from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from finbot.api.account_services import AccountServices, RateLimit
from finbot.api.admin_services import AdminServices
from finbot.api.document_services import DocumentServices
from finbot.api.reconciliation_services import ReconciliationServices
from finbot.api.tax_services import TaxServices
from finbot.domain.exceptions import (
    EmailNotVerifiedError,
    InvalidTokenError,
    RateLimitExceededError,
)
from finbot.domain.models.user import User
from finbot.interfaces.health_probe import IHealthProbe
from finbot.interfaces.rate_limiter import IRateLimiter

HEALTH_PROBES_STATE_KEY = "health_probes"
ACCOUNT_SERVICES_STATE_KEY = "account_services"
DOCUMENT_SERVICES_STATE_KEY = "document_services"
RECONCILIATION_SERVICES_STATE_KEY = "reconciliation_services"
TAX_SERVICES_STATE_KEY = "tax_services"
ADMIN_SERVICES_STATE_KEY = "admin_services"
UNKNOWN_CLIENT = "unknown"

_bearer_scheme = HTTPBearer(auto_error=False, description="Access token from sign-in")


def get_health_probes(request: Request) -> Sequence[IHealthProbe]:
    probes: Sequence[IHealthProbe] = getattr(request.app.state, HEALTH_PROBES_STATE_KEY)
    return probes


def get_account_services(request: Request) -> AccountServices:
    services: AccountServices = getattr(request.app.state, ACCOUNT_SERVICES_STATE_KEY)
    return services


Services = Annotated[AccountServices, Depends(get_account_services)]


def get_document_services(request: Request) -> DocumentServices:
    services: DocumentServices = getattr(request.app.state, DOCUMENT_SERVICES_STATE_KEY)
    return services


Documents = Annotated[DocumentServices, Depends(get_document_services)]


def get_reconciliation_services(request: Request) -> ReconciliationServices:
    services: ReconciliationServices = getattr(request.app.state, RECONCILIATION_SERVICES_STATE_KEY)
    return services


Reconciliation = Annotated[ReconciliationServices, Depends(get_reconciliation_services)]


def get_tax_services(request: Request) -> TaxServices:
    services: TaxServices = getattr(request.app.state, TAX_SERVICES_STATE_KEY)
    return services


Tax = Annotated[TaxServices, Depends(get_tax_services)]


def get_admin_services(request: Request) -> AdminServices:
    services: AdminServices = getattr(request.app.state, ADMIN_SERVICES_STATE_KEY)
    return services


Admin = Annotated[AdminServices, Depends(get_admin_services)]


async def get_current_user(
    services: Services,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
) -> User:
    if credentials is None:
        raise InvalidTokenError("missing access token")
    claims = services.authentication.authenticate(credentials.credentials)
    user = await services.profile.get_profile(claims.user_id)
    if user.is_suspended:
        raise InvalidTokenError("account suspended")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_verified_user(user: CurrentUser) -> User:
    if not user.is_email_verified:
        raise EmailNotVerifiedError("email address not yet confirmed")
    return user


VerifiedUser = Annotated[User, Depends(get_verified_user)]


def rate_limited(scope: str) -> Callable[[Request, AccountServices], Awaitable[None]]:

    async def check(request: Request, services: Services) -> None:
        await _throttle(request, scope, services.rate_limiter, services.rate_limit)

    return check


async def upload_rate_limited(request: Request, documents: Documents) -> None:
    await _throttle(request, "document-upload", documents.rate_limiter, documents.upload_limit)


async def import_rate_limited(request: Request, services: Reconciliation) -> None:
    await _throttle(request, "record-import", services.rate_limiter, services.import_limit)


async def question_rate_limited(user: CurrentUser, services: Tax) -> None:
    limit = services.question_limit
    allowed = await services.rate_limiter.allow(
        f"tax-question:{user.user_id}", limit=limit.attempts, window_seconds=limit.window_seconds
    )
    if not allowed:
        raise RateLimitExceededError("too many tax questions")


async def _throttle(request: Request, scope: str, limiter: IRateLimiter, limit: RateLimit) -> None:
    client = request.client.host if request.client is not None else UNKNOWN_CLIENT
    allowed = await limiter.allow(
        f"{scope}:{client}", limit=limit.attempts, window_seconds=limit.window_seconds
    )
    if not allowed:
        raise RateLimitExceededError(f"too many {scope} attempts")
