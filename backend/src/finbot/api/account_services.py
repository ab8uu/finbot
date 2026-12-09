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
    attempts: int
    window_seconds: int


@dataclass(frozen=True, slots=True)
class RefreshCookiePolicy:
    secure: bool
    max_age_seconds: int


@dataclass(frozen=True, slots=True)
class AccountServices:
    registration: RegistrationService
    authentication: AuthenticationService
    password_reset: PasswordResetService
    profile: ProfileService
    consent: ConsentService
    closure: AccountClosureService
    rate_limiter: IRateLimiter
    rate_limit: RateLimit
    refresh_cookie: RefreshCookiePolicy
    human_check: IHumanCheck = field(default_factory=NoHumanCheck)
