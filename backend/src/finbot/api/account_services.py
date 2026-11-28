"""Everything the account routers need, built once by the composition root.

Routers receive this container through a dependency, never by constructing
services themselves, so tests run the real routers over in-memory fakes.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from finbot.application.account_closure_service import AccountClosureService
from finbot.application.authentication_service import AuthenticationService
from finbot.application.consent_service import ConsentService
from finbot.application.password_reset_service import PasswordResetService
from finbot.application.profile_service import ProfileService
from finbot.application.registration_service import RegistrationService
from finbot.interfaces.human_check import IHumanCheck, NoHumanCheck
from finbot.interfaces.rate_limiter import IRateLimiter


@dataclass(frozen=True, slots=True)
class RateLimit:
    """How many attempts one client may make per window on a throttled endpoint."""

    attempts: int
    window_seconds: int


@dataclass(frozen=True, slots=True)
class RefreshCookiePolicy:
    """Attributes of the httpOnly cookie that carries the refresh token."""

    secure: bool
    max_age_seconds: int


@dataclass(frozen=True, slots=True)
class AccountServices:
    """Application services and HTTP policies for UC-01 to UC-03."""

    registration: RegistrationService
    authentication: AuthenticationService
    password_reset: PasswordResetService
    profile: ProfileService
    consent: ConsentService
    closure: AccountClosureService
    rate_limiter: IRateLimiter
    rate_limit: RateLimit
    refresh_cookie: RefreshCookiePolicy
    # reCAPTCHA at sign-up and sign-in; off unless a secret key is configured.
    human_check: IHumanCheck = field(default_factory=NoHumanCheck)
