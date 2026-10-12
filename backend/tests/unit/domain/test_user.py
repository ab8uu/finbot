from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from finbot.domain.enums import UserRole
from finbot.domain.models.user import LockoutPolicy, User

NOW = datetime(2026, 10, 12, 9, 0, tzinfo=UTC)
POLICY = LockoutPolicy(max_consecutive_failures=5, lock_duration=timedelta(minutes=15))


def _user(**overrides: object) -> User:
    values: dict[str, object] = {
        "user_id": uuid4(),
        "full_name": "Test Person",
        "email": "person@example.test",
        "password_hash": "hash",
        "role": UserRole.CITIZEN,
        "created_at": NOW,
    }
    values.update(overrides)
    return User(**values)  # type: ignore[arg-type]


def test_new_user_is_unverified_and_without_consent() -> None:
    user = _user()

    assert (user.is_email_verified, user.has_consent) == (False, False)


def test_failed_login_below_limit_only_counts() -> None:
    user = _user(failed_login_count=3)

    after = user.after_failed_login(NOW, POLICY)

    assert (after.failed_login_count, after.locked_until) == (4, None)


def test_fifth_consecutive_failure_locks_account() -> None:
    user = _user(failed_login_count=4)

    after = user.after_failed_login(NOW, POLICY)

    assert after.locked_until == NOW + timedelta(minutes=15)


def test_failure_after_an_expired_lock_clears_the_stale_lock() -> None:
    user = _user(failed_login_count=0, locked_until=NOW - timedelta(minutes=1))

    after = user.after_failed_login(NOW, POLICY)

    assert (after.failed_login_count, after.locked_until) == (1, None)


def test_lockout_resets_failure_counter() -> None:
    user = _user(failed_login_count=4)

    after = user.after_failed_login(NOW, POLICY)

    assert after.failed_login_count == 0


@pytest.mark.parametrize(
    ("minutes_later", "expected"), [(0, True), (14, True), (15, False), (16, False)]
)
def test_is_locked_until_lock_expires(minutes_later: int, expected: bool) -> None:
    user = _user(locked_until=NOW + timedelta(minutes=15))

    assert user.is_locked(NOW + timedelta(minutes=minutes_later)) is expected


def test_successful_login_clears_failures_and_lock() -> None:
    user = _user(failed_login_count=2, locked_until=NOW)

    after = user.after_successful_login()

    assert (after.failed_login_count, after.locked_until) == (0, None)


def test_new_password_lifts_lockout() -> None:
    user = _user(failed_login_count=3, locked_until=NOW + timedelta(minutes=5))

    after = user.with_password("new-hash")

    assert (after.password_hash, after.locked_until, after.failed_login_count) == (
        "new-hash",
        None,
        0,
    )


def test_new_email_is_unverified() -> None:
    user = _user(email_verified_at=NOW)

    after = user.with_new_email("other@example.test")

    assert (after.email, after.is_email_verified) == ("other@example.test", False)


def test_verify_email_records_time() -> None:
    assert _user().with_verified_email(NOW).email_verified_at == NOW


def test_full_name_is_replaced() -> None:
    assert _user().with_full_name("Renamed Person").full_name == "Renamed Person"


def test_consent_grant_and_withdraw_round_trip() -> None:
    granted = _user().with_consent(NOW)

    withdrawn = granted.without_consent()

    assert (granted.has_consent, withdrawn.has_consent) == (True, False)


def test_state_changes_never_mutate_the_original() -> None:
    user = _user()

    user.with_consent(NOW)

    assert user.has_consent is False
