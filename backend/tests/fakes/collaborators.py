"""Controllable clock, recording outbox and rate limiter, and a counting hasher."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

from finbot.interfaces.email_outbox import EmailKind, OutboundEmail
from finbot.security.password_hasher import BcryptPasswordHasher

FAST_ROUNDS = 4


class FakeClock:
    """Time stands still until a test moves it."""

    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now

    def advance(self, delta: timedelta) -> None:
        self._now += delta


class RecordingOutbox:
    """Captures queued email instead of sending it."""

    def __init__(self) -> None:
        self.messages: list[OutboundEmail] = []
        self.is_unavailable = False

    async def enqueue(self, message: OutboundEmail) -> None:
        if self.is_unavailable:
            raise ConnectionError("simulated queue outage")
        self.messages.append(message)

    def last(self, kind: EmailKind) -> OutboundEmail:
        return next(m for m in reversed(self.messages) if m.kind is kind)

    def token_in_last(self, kind: EmailKind) -> str:
        link = self.last(kind).link
        assert link is not None
        return link.split("#token=", 1)[1]


class CountingHasher:
    """Real bcrypt at minimum cost, counting calls to prove equal work on every path."""

    def __init__(self) -> None:
        self._inner = BcryptPasswordHasher(rounds=FAST_ROUNDS)
        self.hash_calls = 0
        self.verify_calls = 0

    def hash(self, password: str) -> str:
        self.hash_calls += 1
        return self._inner.hash(password)

    def verify(self, password: str, password_hash: str) -> bool:
        self.verify_calls += 1
        return self._inner.verify(password, password_hash)


class FakeRateLimiter:
    """Counts attempts per key with a fixed limit and no expiry."""

    def __init__(self) -> None:
        self.attempts: defaultdict[str, int] = defaultdict(int)

    async def allow(self, key: str, *, limit: int, window_seconds: int) -> bool:
        self.attempts[key] += 1
        return self.attempts[key] <= limit
