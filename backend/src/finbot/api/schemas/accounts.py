"""Request and response bodies for accounts, sessions, profile and consent (UC-01 to UC-03).

Schemas check shape only - lengths, formats, allowed values. Business rules
(password policy, uniqueness, who may change what) stay in the application
services, so a rule is enforced the same way however a request arrives.
Passwords are never stripped: leading or trailing spaces are part of them.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from finbot.application.consent_service import WithdrawalConsequence, WithdrawalImpact
from finbot.application.session_issuer import SessionTokens
from finbot.domain.enums import UserRole
from finbot.domain.models.user import EMAIL_MAX_LENGTH, FULL_NAME_MAX_LENGTH, User

# Generous enough for any passphrase; the policy's own byte limit is checked later
# so that an over-long password gets the policy's reason code, not a generic error.
PASSWORD_INPUT_MAX_LENGTH = 1024
# Email-link tokens are 43 URL-safe characters; anything far longer is not one.
EMAIL_LINK_TOKEN_MAX_LENGTH = 256

FullName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=FULL_NAME_MAX_LENGTH)
]
Password = Annotated[str, StringConstraints(min_length=1, max_length=PASSWORD_INPUT_MAX_LENGTH)]
EmailLinkToken = Annotated[
    str, StringConstraints(min_length=1, max_length=EMAIL_LINK_TOKEN_MAX_LENGTH)
]
# What the "I'm not a robot" box gave the browser; required only when reCAPTCHA is on.
CaptchaToken = Annotated[str | None, StringConstraints(max_length=4096)]
SelfRegistrableRole = Literal[UserRole.CITIZEN, UserRole.TAX_PROFESSIONAL]


class _Request(BaseModel):
    """Unknown fields are refused, so a typo is an error rather than silently ignored."""

    model_config = ConfigDict(extra="forbid")


class RegistrationRequest(_Request):
    """UC-01 steps 2-3: the registration form."""

    full_name: FullName
    email: EmailStr
    password: Password
    role: SelfRegistrableRole
    captcha_token: CaptchaToken = None


class EmailVerificationRequest(_Request):
    """The token from the confirmation link's ``#token=`` fragment."""

    token: EmailLinkToken


class LoginRequest(_Request):
    """UC-02 step 2. The email is not format-checked here: a malformed one simply fails."""

    email: Annotated[str, StringConstraints(min_length=1, max_length=EMAIL_MAX_LENGTH)]
    password: Password
    captcha_token: CaptchaToken = None


class PasswordResetRequest(_Request):
    """UC-02 A1.2: ask for a reset link."""

    email: EmailStr


class PasswordResetConfirmation(_Request):
    """UC-02 A1.2: the token from the reset link and the new password."""

    token: EmailLinkToken
    new_password: Password


class ProfileUpdateRequest(_Request):
    """UC-03 A3: change any subset of the details. A new email needs the current password."""

    full_name: FullName | None = None
    email: EmailStr | None = None
    current_password: Password | None = None


class PasswordChangeRequest(_Request):
    """UC-03 A3.3: change the password while signed in."""

    current_password: Password
    new_password: Password


class ConsentWithdrawalRequest(_Request):
    """UC-03 A2.3 and E2.3: withdrawal happens only when the consequences are confirmed."""

    consequences_confirmed: bool


class AccountClosureRequest(_Request):
    """Delete the account: the password again, and an explicit confirmation."""

    current_password: Password
    confirmed: bool


class ActiveSessionsResponse(BaseModel):
    """How many browsers are signed in to the account, this one included."""

    active: int


class AccountResponse(BaseModel):
    """The signed-in user's own account. Never includes credentials or lockout state."""

    user_id: UUID
    full_name: str
    email: str
    role: UserRole
    email_verified: bool
    consent_granted_at: datetime | None
    created_at: datetime

    @classmethod
    def of(cls, user: User) -> AccountResponse:
        """Project the domain user onto the public fields."""
        return cls(
            user_id=user.user_id,
            full_name=user.full_name,
            email=user.email,
            role=user.role,
            email_verified=user.is_email_verified,
            consent_granted_at=user.consent_granted_at,
            created_at=user.created_at,
        )


class SessionResponse(BaseModel):
    """A new session. The refresh token is not here: it travels only in an httpOnly cookie."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 - the OAuth 2 token type, not a secret
    expires_at: datetime
    account: AccountResponse

    @classmethod
    def of(cls, session: SessionTokens) -> SessionResponse:
        """Expose the access token and account; keep the refresh token out of the body."""
        return cls(
            access_token=session.access_token,
            expires_at=session.access_expires_at,
            account=AccountResponse.of(session.user),
        )


class WithdrawalImpactResponse(BaseModel):
    """UC-03: what withdrawing consent would do, shown before the user confirms."""

    consequences: list[WithdrawalConsequence]
    affected_records: dict[str, Annotated[int, Field(ge=0)]]

    @classmethod
    def of(cls, impact: WithdrawalImpact) -> WithdrawalImpactResponse:
        """Copy the service's description into the response shape."""
        return cls(
            consequences=list(impact.consequences), affected_records=dict(impact.affected_records)
        )
