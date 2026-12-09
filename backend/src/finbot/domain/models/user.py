from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from uuid import UUID

from finbot.domain.enums import UserRole

FULL_NAME_MAX_LENGTH = 150
EMAIL_MAX_LENGTH = 320


@dataclass(frozen=True, slots=True)
class LockoutPolicy:
    max_consecutive_failures: int
    lock_duration: timedelta


@dataclass(frozen=True, slots=True)
class User:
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
    suspended_at: datetime | None = None

    @property
    def is_email_verified(self) -> bool:
        return self.email_verified_at is not None

    @property
    def has_consent(self) -> bool:
        return self.consent_granted_at is not None

    @property
    def is_suspended(self) -> bool:
        return self.suspended_at is not None

    def suspended(self, now: datetime) -> User:
        return replace(self, suspended_at=now)

    def reinstated(self) -> User:
        return replace(self, suspended_at=None)

    def unlocked(self) -> User:
        return replace(self, failed_login_count=0, locked_until=None)

    def with_role(self, role: UserRole) -> User:
        return replace(self, role=role)

    def is_locked(self, now: datetime) -> bool:
        return self.locked_until is not None and now < self.locked_until

    def after_failed_login(self, now: datetime, policy: LockoutPolicy) -> User:
        failures = self.failed_login_count + 1
        if failures >= policy.max_consecutive_failures:
            return replace(self, failed_login_count=0, locked_until=now + policy.lock_duration)
        return replace(self, failed_login_count=failures, locked_until=None)

    def after_successful_login(self) -> User:
        return replace(self, failed_login_count=0, locked_until=None)

    def with_password(self, password_hash: str) -> User:
        return replace(self, password_hash=password_hash, failed_login_count=0, locked_until=None)

    def with_verified_email(self, now: datetime) -> User:
        return replace(self, email_verified_at=now)

    def with_new_email(self, email: str) -> User:
        return replace(self, email=email, email_verified_at=None)

    def with_full_name(self, full_name: str) -> User:
        return replace(self, full_name=full_name)

    def with_consent(self, now: datetime) -> User:
        return replace(self, consent_granted_at=now)

    def closed(self, now: datetime, password_hash: str) -> User:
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
        return replace(self, consent_granted_at=None)
