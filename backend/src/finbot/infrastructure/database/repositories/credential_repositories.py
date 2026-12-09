from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from finbot.domain.enums import EmailTokenPurpose
from finbot.domain.models.credentials import EmailToken, RefreshSession
from finbot.infrastructure.database.tables import credentials as tables


class SqlSessionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, session: RefreshSession) -> None:
        self._session.add(
            tables.RefreshToken(
                token_id=session.token_id,
                user_id=session.user_id,
                token_hash=session.token_hash,
                issued_at=session.issued_at,
                expires_at=session.expires_at,
                revoked_at=session.revoked_at,
            )
        )
        await self._session.flush()

    async def get_by_hash(
        self, token_hash: str, *, for_update: bool = False
    ) -> RefreshSession | None:
        statement = select(tables.RefreshToken).where(tables.RefreshToken.token_hash == token_hash)
        if for_update:
            statement = statement.with_for_update()
        row = (await self._session.execute(statement)).scalar_one_or_none()
        if row is None:
            return None
        return RefreshSession(
            token_id=row.token_id,
            user_id=row.user_id,
            token_hash=row.token_hash,
            issued_at=row.issued_at,
            expires_at=row.expires_at,
            revoked_at=row.revoked_at,
        )

    async def revoke(self, token_id: UUID, at: datetime) -> None:
        await self._session.execute(
            update(tables.RefreshToken)
            .where(
                tables.RefreshToken.token_id == token_id, tables.RefreshToken.revoked_at.is_(None)
            )
            .values(revoked_at=at)
        )

    async def revoke_all_for_user(self, user_id: UUID, at: datetime) -> int:
        result = await self._session.execute(
            update(tables.RefreshToken)
            .where(tables.RefreshToken.user_id == user_id, tables.RefreshToken.revoked_at.is_(None))
            .values(revoked_at=at)
        )
        return int(result.rowcount)  # type: ignore[attr-defined]

    async def count_active_for_user(self, user_id: UUID, now: datetime) -> int:
        statement = (
            select(func.count())
            .select_from(tables.RefreshToken)
            .where(
                tables.RefreshToken.user_id == user_id,
                tables.RefreshToken.revoked_at.is_(None),
                tables.RefreshToken.expires_at > now,
            )
        )
        return int((await self._session.execute(statement)).scalar_one())


class SqlEmailTokenRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, token: EmailToken) -> None:
        self._session.add(
            tables.EmailToken(
                token_id=token.token_id,
                user_id=token.user_id,
                purpose=token.purpose,
                token_hash=token.token_hash,
                expires_at=token.expires_at,
                consumed_at=token.consumed_at,
            )
        )
        await self._session.flush()

    async def get_by_hash(self, token_hash: str, *, for_update: bool = False) -> EmailToken | None:
        statement = select(tables.EmailToken).where(tables.EmailToken.token_hash == token_hash)
        if for_update:
            statement = statement.with_for_update()
        row = (await self._session.execute(statement)).scalar_one_or_none()
        if row is None:
            return None
        return EmailToken(
            token_id=row.token_id,
            user_id=row.user_id,
            purpose=row.purpose,
            token_hash=row.token_hash,
            expires_at=row.expires_at,
            consumed_at=row.consumed_at,
        )

    async def consume(self, token_id: UUID, at: datetime) -> None:
        await self._session.execute(
            update(tables.EmailToken)
            .where(tables.EmailToken.token_id == token_id, tables.EmailToken.consumed_at.is_(None))
            .values(consumed_at=at)
        )

    async def consume_unused_for_user(
        self, user_id: UUID, purpose: EmailTokenPurpose, at: datetime
    ) -> int:
        result = await self._session.execute(
            update(tables.EmailToken)
            .where(
                tables.EmailToken.user_id == user_id,
                tables.EmailToken.purpose == purpose,
                tables.EmailToken.consumed_at.is_(None),
            )
            .values(consumed_at=at)
        )
        return int(result.rowcount)  # type: ignore[attr-defined]
