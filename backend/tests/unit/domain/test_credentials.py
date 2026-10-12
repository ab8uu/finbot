from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from finbot.domain.enums import EmailTokenPurpose
from finbot.domain.models.credentials import EmailToken, RefreshSession

NOW = datetime(2026, 10, 12, 9, 0, tzinfo=UTC)
LATER = NOW + timedelta(hours=1)


def _session(revoked_at: datetime | None = None) -> RefreshSession:
    return RefreshSession(uuid4(), uuid4(), "h", NOW, LATER, revoked_at)


def _token(consumed_at: datetime | None = None) -> EmailToken:
    return EmailToken(uuid4(), uuid4(), EmailTokenPurpose.VERIFY, "h", LATER, consumed_at)


def test_session_is_active_before_expiry() -> None:
    assert _session().is_active(NOW) is True


def test_session_is_inactive_at_expiry() -> None:
    assert _session().is_active(LATER) is False


def test_revoked_session_is_inactive() -> None:
    assert _session(revoked_at=NOW).is_active(NOW) is False


def test_email_token_is_usable_once_before_expiry() -> None:
    assert _token().is_usable(NOW) is True


def test_consumed_email_token_is_not_usable() -> None:
    assert _token(consumed_at=NOW).is_usable(NOW) is False


def test_expired_email_token_is_not_usable() -> None:
    assert _token().is_usable(LATER) is False
