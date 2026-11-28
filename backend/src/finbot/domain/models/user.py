"""The account holder and the rules that change its state.

State changes return a new ``User`` rather than mutating one, so a service can
compute the next state, persist it and audit it as one explicit step.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from uuid import UUID

from finbot.domain.enums import UserRole

FULL_NAME_MAX_LENGTH = 150
EMAIL_MAX_LENGTH = 320  # RFC 5321: 64-character local part + @ + 255-character domain


@dataclass(frozen=True, slots=True)
class LockoutPolicy:
    """UC-02 E1.3: how many consecutive failures lock an account, and for how long."""

    max_consecutive_failures: int
    lock_duration: timedelta


@dataclass(frozen=True, slots=True)
class User:
    """A registered account. ``email`` is stored normalised (trimmed, lower-case)."""

    user_id: UUID
    full_name: str
    email: str
    password_hash: str
    role: UserRole
    created_at: datetime
    email_verified_at: datetime | None = None
    consent_granted_at: datetime | None = None
    failed_login_count: int = 0
    locked_until: datetime | None = None
    # Set by a Platform Admin; a suspended account cannot sign in or use a session.
    suspended_at: datetime | None = None

    @property
    def is_email_verified(self) -> bool:
        """UC-02 A3.3: an unverified account gets a restricted session."""
        return self.email_verified_at is not None

    @property
    def has_consent(self) -> bool:
        """UC-04 precondition 2: processing requires recorded consent."""
        return self.consent_granted_at is not None

    @property
    def is_suspended(self) -> bool:
        """An administrator has suspended the account."""
        return self.suspended_at is not None

    def suspended(self, now: datetime) -> User:
        """Suspend the account; its sessions are ended by the caller."""
        return replace(self, suspended_at=now)

    def reinstated(self) -> User:
        """Lift a suspension."""
        return replace(self, suspended_at=None)

    def unlocked(self) -> User:
        """Lift a lockout from failed sign-ins early (an administrator's decision)."""
        return replace(self, failed_login_count=0, locked_until=None)

    def with_role(self, role: UserRole) -> User:
        """Change what the account may do."""
        return replace(self, role=role)

    def is_locked(self, now: datetime) -> bool:
        """True while a lockout from repeated failures is still running."""
        return self.locked_until is not None and now < self.locked_until

    def after_failed_login(self, now: datetime, policy: LockoutPolicy) -> User:
        """Count a failure; the failure that reaches the limit starts the lockout.

        Only called while the account is not locked, so any ``locked_until`` still
        present is an expired lock and is cleared rather than carried forward.
        """
        failures = self.failed_login_count + 1
        if failures >= policy.max_consecutive_failures:
            return replace(self, failed_login_count=0, locked_until=now + policy.lock_duration)
        return replace(self, failed_login_count=failures, locked_until=None)

    def after_successful_login(self) -> User:
        """A success ends the run of consecutive failures."""
        return replace(self, failed_login_count=0, locked_until=None)

    def with_password(self, password_hash: str) -> User:
        """New password; any lockout is lifted because the owner proved control."""
        return replace(self, password_hash=password_hash, failed_login_count=0, locked_until=None)

    def with_verified_email(self, now: datetime) -> User:
        """Mark the current address as confirmed."""
        return replace(self, email_verified_at=now)

    def with_new_email(self, email: str) -> User:
        """A changed address is unconfirmed until its owner follows the new link."""
        return replace(self, email=email, email_verified_at=None)

    def with_full_name(self, full_name: str) -> User:
        """Rename the account holder."""
        return replace(self, full_name=full_name)

    def with_consent(self, now: datetime) -> User:
        """UC-03 A1.3: record consent."""
        return replace(self, consent_granted_at=now)

    def closed(self, now: datetime, password_hash: str) -> User:
        """The owner deleted the account; it keeps no personal details and never signs in.

        The row stays only so the audit trail keeps its subject.
        """
        return replace(
            self,
            full_name="Deleted account",
            email=f"deleted-{self.user_id}@deleted.invalid",
            password_hash=password_hash,
            consent_granted_at=None,
            failed_login_count=0,
            locked_until=None,
            suspended_at=now,
        )

    def without_consent(self) -> User:
        """UC-03 A2.3: clear consent; processing stops for new material."""
        return replace(self, consent_granted_at=None)
