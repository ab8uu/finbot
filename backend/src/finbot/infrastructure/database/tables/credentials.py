"""``refresh_tokens`` and ``email_tokens`` (brief section 7). Only hashes are stored."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import CHAR, DateTime, Enum, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from finbot.domain.enums import EmailTokenPurpose
from finbot.infrastructure.database.base import Base, TimestampsMixin

SHA256_HEX_LENGTH = 64

email_token_purpose_enum = Enum(
    EmailTokenPurpose,
    name="email_token_purpose",
    values_callable=lambda members: [m.value for m in members],
)


class RefreshToken(TimestampsMixin, Base):
    """One issued refresh token; revoked on rotation, logout or password change."""

    __tablename__ = "refresh_tokens"

    token_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(CHAR(SHA256_HEX_LENGTH), nullable=False, unique=True)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EmailToken(TimestampsMixin, Base):
    """A single-use confirmation or reset link."""

    __tablename__ = "email_tokens"
    __table_args__ = (Index("ix_email_tokens_user_id_purpose", "user_id", "purpose"),)

    token_id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False
    )
    purpose: Mapped[EmailTokenPurpose] = mapped_column(email_token_purpose_enum, nullable=False)
    token_hash: Mapped[str] = mapped_column(CHAR(SHA256_HEX_LENGTH), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
