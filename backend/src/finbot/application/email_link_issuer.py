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
    verification: timedelta
    password_reset: timedelta


class EmailLinkIssuer:
    def __init__(
        self, *, tokens: ITokenService, links: EmailLinks, lifetimes: EmailTokenLifetimes
    ) -> None:
        self._tokens = tokens
        self._links = links
        self._lifetimes = lifetimes

    async def issue(
        self, unit: IUnitOfWork, user: User, purpose: EmailTokenPurpose, *, now: datetime
    ) -> str:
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
