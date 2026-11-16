"""IUserRepository over PostgreSQL."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import Select, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from finbot.domain.exceptions import DuplicateEmailError
from finbot.domain.models.user import User
from finbot.infrastructure.database.tables import user as user_table

UNIQUE_EMAIL_CONSTRAINT = "uq_users_email"


class SqlUserRepository:
    """Maps ``users`` rows to and from the domain ``User``."""

    def __init__(self, session: AsyncSession) -> None:
        """Operates inside the unit of work's session and transaction."""
        self._session = session

    async def add(self, user: User) -> None:
        """Insert; a concurrent registration of the same email raises DuplicateEmailError."""
        self._session.add(
            user_table.User(
                user_id=user.user_id,
                full_name=user.full_name,
                email=user.email,
                password_hash=user.password_hash,
                role=user.role,
                created_at=user.created_at,
                email_verified_at=user.email_verified_at,
                consent_granted_at=user.consent_granted_at,
                failed_login_count=user.failed_login_count,
                locked_until=user.locked_until,
                suspended_at=user.suspended_at,
            )
        )
        try:
            await self._session.flush()
        except IntegrityError as error:
            if UNIQUE_EMAIL_CONSTRAINT in str(error.orig):
                raise DuplicateEmailError("email already registered") from error
            raise

    async def get(self, user_id: UUID, *, for_update: bool = False) -> User | None:
        """Load by primary key."""
        statement = select(user_table.User).where(user_table.User.user_id == user_id)
        return await self._first(statement, for_update=for_update)

    async def get_by_email(self, email: str, *, for_update: bool = False) -> User | None:
        """Load by normalised email."""
        statement = select(user_table.User).where(user_table.User.email == email)
        return await self._first(statement, for_update=for_update)

    async def save(self, user: User) -> None:
        """Copy every mutable field onto the stored row."""
        row = await self._session.get(user_table.User, user.user_id)
        if row is None:
            raise LookupError("cannot save a user that was never added")
        row.full_name = user.full_name
        row.email = user.email
        row.password_hash = user.password_hash
        row.email_verified_at = user.email_verified_at
        row.consent_granted_at = user.consent_granted_at
        row.failed_login_count = user.failed_login_count
        row.locked_until = user.locked_until
        row.suspended_at = user.suspended_at
        row.role = user.role
        await self._session.flush()

    async def _first(self, statement: Select[user_table.User], *, for_update: bool) -> User | None:
        query = statement.with_for_update() if for_update else statement
        row = (await self._session.execute(query)).scalar_one_or_none()
        return _to_domain(row) if row is not None else None


def _to_domain(row: user_table.User) -> User:
    return User(
        user_id=row.user_id,
        full_name=row.full_name,
        email=row.email,
        password_hash=row.password_hash,
        role=row.role,
        created_at=row.created_at,
        email_verified_at=row.email_verified_at,
        consent_granted_at=row.consent_granted_at,
        failed_login_count=row.failed_login_count,
        locked_until=row.locked_until,
        suspended_at=row.suspended_at,
    )
