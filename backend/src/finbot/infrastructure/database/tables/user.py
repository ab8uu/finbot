"""``users`` table (brief section 7, SRS Fig 4.12)."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, Enum, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from finbot.domain.enums import UserRole
from finbot.infrastructure.database.base import Base, TimestampsMixin

FULL_NAME_MAX_LENGTH = 150
EMAIL_MAX_LENGTH = 320  # RFC 5321: 64-character local part + @ + 255-character domain
PASSWORD_HASH_MAX_LENGTH = 255

user_role_enum = Enum(
    UserRole, name="user_role", values_callable=lambda members: [m.value for m in members]
)


class User(TimestampsMixin, Base):
    """A registered account. Emails are stored lower-case; a constraint guarantees it."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="email_is_lowercase"),
        CheckConstraint("failed_login_count >= 0", name="failed_login_count_non_negative"),
    )

    user_id: Mapped[UUID] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(FULL_NAME_MAX_LENGTH), nullable=False)
    email: Mapped[str] = mapped_column(String(EMAIL_MAX_LENGTH), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(PASSWORD_HASH_MAX_LENGTH), nullable=False)
    role: Mapped[UserRole] = mapped_column(user_role_enum, nullable=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consent_granted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_login_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
