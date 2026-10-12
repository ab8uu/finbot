"""Issuing single-use email links (confirmation and password reset).

Used by registration (UC-01), password reset (UC-02 A1.2) and email change
(UC-03). Issuing a new link always retires older unused links of the same
purpose, so only the most recent email in someone's inbox works.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import uuid4

from finbot.application.email_links import EmailLinks
from finbot.domain.enums import EmailTokenPurpose
from finbot.domain.models.credentials import EmailToken
from finbot.domain.models.user import User
from finbot.interfaces.repositories.unit_of_work import IUnitOfWork
from finbot.interfaces.token_service import ITokenService


@dataclass(frozen=True, slots=True)
class EmailTokenLifetimes:
    """How long each kind of emailed link stays valid."""

    verification: timedelta
    password_reset: timedelta


class EmailLinkIssuer:
    """Stores a hashed token in the caller's transaction and returns the link to email."""

    def __init__(
        self, *, tokens: ITokenService, links: EmailLinks, lifetimes: EmailTokenLifetimes
    ) -> None:
        """Collaborators are injected at the composition root."""
        self._tokens = tokens
        self._links = links
        self._lifetimes = lifetimes

    async def issue(
        self, unit: IUnitOfWork, user: User, purpose: EmailTokenPurpose, *, now: datetime
    ) -> str:
        """Retire older links of this purpose, store a new one, return its URL."""
        await unit.email_tokens.consume_unused_for_user(user.user_id, purpose, now)
        secret = self._tokens.new_opaque_token()
        lifetime = (
            self._lifetimes.verification
            if purpose is EmailTokenPurpose.VERIFY
            else self._lifetimes.password_reset
        )
        await unit.email_tokens.add(
            EmailToken(uuid4(), user.user_id, purpose, secret.token_hash, now + lifetime)
        )
        if purpose is EmailTokenPurpose.VERIFY:
            return self._links.verify_email(secret.raw)
        return self._links.reset_password(secret.raw)
