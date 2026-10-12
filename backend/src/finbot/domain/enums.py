"""Closed vocabularies shared across layers.

Values are stable strings: they are persisted (database enums, audit entries)
and returned by the API, so renaming a member is a migration, not a refactor.
"""

from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    """The three actors of the SRS. Registration offers only the first two (UC-01)."""

    CITIZEN = "CITIZEN"
    TAX_PROFESSIONAL = "TAX_PROFESSIONAL"
    PLATFORM_ADMIN = "PLATFORM_ADMIN"


SELF_REGISTRABLE_ROLES = frozenset({UserRole.CITIZEN, UserRole.TAX_PROFESSIONAL})


class EmailTokenPurpose(StrEnum):
    """Why a single-use email token was issued (brief section 7, ``email_tokens``)."""

    VERIFY = "VERIFY"
    RESET = "RESET"


class AuditAction(StrEnum):
    """Every state-changing account event (NFR-DAT-02). Details never hold PII."""

    ACCOUNT_REGISTERED = "account.registered"
    ADMIN_SEEDED = "account.admin_seeded"
    REGISTRATION_EXISTING_EMAIL = "account.registration_existing_email"
    EMAIL_VERIFIED = "account.email_verified"
    VERIFICATION_EMAIL_SENT = "account.verification_email_sent"
    LOGIN_SUCCEEDED = "session.login_succeeded"
    LOGIN_FAILED = "session.login_failed"
    ACCOUNT_LOCKED = "session.account_locked"
    REFRESH_TOKEN_REUSED = "session.refresh_token_reused"
    LOGGED_OUT = "session.logged_out"
    PASSWORD_RESET_REQUESTED = "password.reset_requested"
    PASSWORD_RESET_COMPLETED = "password.reset_completed"
    PASSWORD_CHANGED = "password.changed"
    PROFILE_UPDATED = "profile.updated"
    EMAIL_CHANGED = "profile.email_changed"
    CONSENT_GRANTED = "consent.granted"
    CONSENT_WITHDRAWN = "consent.withdrawn"


class LoginFailureReason(StrEnum):
    """Recorded in the audit trail only - the client always sees one generic failure."""

    UNKNOWN_ACCOUNT = "unknown_account"
    WRONG_PASSWORD = "wrong_password"
    ACCOUNT_LOCKED = "account_locked"
