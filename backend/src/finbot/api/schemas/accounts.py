from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from finbot.application.consent_service import WithdrawalConsequence, WithdrawalImpact
from finbot.application.session_issuer import SessionTokens
from finbot.domain.enums import UserRole
from finbot.domain.models.user import EMAIL_MAX_LENGTH, FULL_NAME_MAX_LENGTH, User

PASSWORD_INPUT_MAX_LENGTH = 1024
EMAIL_LINK_TOKEN_MAX_LENGTH = 256

FullName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=FULL_NAME_MAX_LENGTH)
]
Password = Annotated[str, StringConstraints(min_length=1, max_length=PASSWORD_INPUT_MAX_LENGTH)]
EmailLinkToken = Annotated[
    str, StringConstraints(min_length=1, max_length=EMAIL_LINK_TOKEN_MAX_LENGTH)
]
CaptchaToken = Annotated[str | None, StringConstraints(max_length=4096)]
SelfRegistrableRole = Literal[UserRole.CITIZEN, UserRole.TAX_PROFESSIONAL]


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegistrationRequest(_Request):
    full_name: FullName
    email: EmailStr
    password: Password
    role: SelfRegistrableRole
    captcha_token: CaptchaToken = None


class EmailVerificationRequest(_Request):
    token: EmailLinkToken


class LoginRequest(_Request):
    email: Annotated[str, StringConstraints(min_length=1, max_length=EMAIL_MAX_LENGTH)]
    password: Password
    captcha_token: CaptchaToken = None


class PasswordResetRequest(_Request):
    email: EmailStr


class PasswordResetConfirmation(_Request):
    token: EmailLinkToken
    new_password: Password


class ProfileUpdateRequest(_Request):
    full_name: FullName | None = None
    email: EmailStr | None = None
    current_password: Password | None = None


class PasswordChangeRequest(_Request):
    current_password: Password
    new_password: Password


class ConsentWithdrawalRequest(_Request):
    consequences_confirmed: bool


class AccountClosureRequest(_Request):
    current_password: Password
    confirmed: bool


class ActiveSessionsResponse(BaseModel):
    active: int


class AccountResponse(BaseModel):
    user_id: UUID
    full_name: str
    email: str
    role: UserRole
    email_verified: bool
    consent_granted_at: datetime | None
    created_at: datetime

    @classmethod
    def of(cls, user: User) -> AccountResponse:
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
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 - the OAuth 2 token type, not a secret
    expires_at: datetime
    account: AccountResponse

    @classmethod
    def of(cls, session: SessionTokens) -> SessionResponse:
        return cls(
            access_token=session.access_token,
            expires_at=session.access_expires_at,
            account=AccountResponse.of(session.user),
        )


class WithdrawalImpactResponse(BaseModel):
    consequences: list[WithdrawalConsequence]
    affected_records: dict[str, Annotated[int, Field(ge=0)]]

    @classmethod
    def of(cls, impact: WithdrawalImpact) -> WithdrawalImpactResponse:
        return cls(
            consequences=list(impact.consequences), affected_records=dict(impact.affected_records)
        )
