"""Seed the first Platform Admin from configuration (brief section 11, M1).

UC-01 creates only Citizen and Tax Professional accounts, yet UC-02 lets a
Platform Admin log in, so the first admin cannot come from the UI - by design.

Idempotent: if FINBOT_ADMIN_EMAIL is unset the migration does nothing, and if
that address already exists it is left untouched, so re-running is always
safe and never resets an admin's password. The password must satisfy the same
policy as every other account; a weak one fails the migration loudly.

Revision ID: 0002_seed_admin
Revises: 0001_accounts
Create Date: 2026-10-12
"""

from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

from finbot.config import AdminSeedSettings
from finbot.domain.enums import AuditAction, UserRole
from finbot.domain.password_policy import find_password_violations
from finbot.security.password_hasher import BcryptPasswordHasher

revision: str = "0002_seed_admin"
down_revision: str | None = "0001_accounts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_logger = logging.getLogger("alembic.runtime.migration")


def upgrade() -> None:
    settings = AdminSeedSettings()  # type: ignore[call-arg]
    if not settings.admin_email or settings.admin_password is None:
        _logger.info("admin seed skipped: FINBOT_ADMIN_EMAIL / FINBOT_ADMIN_PASSWORD not set")
        return
    email = settings.admin_email.strip().lower()
    password = settings.admin_password.get_secret_value()
    violations = find_password_violations(password, email)
    if violations:
        raise ValueError(f"FINBOT_ADMIN_PASSWORD violates the password policy: {violations}")

    connection = op.get_bind()
    existing = connection.execute(
        sa.text("SELECT 1 FROM users WHERE email = :email"), {"email": email}
    ).first()
    if existing is not None:
        _logger.info("admin seed skipped: an account with that email already exists")
        return

    now = datetime.now(UTC)
    user_id = uuid4()
    password_hash = BcryptPasswordHasher(settings.password_hash_rounds).hash(password)
    connection.execute(
        sa.text(
            "INSERT INTO users (user_id, full_name, email, password_hash, role, email_verified_at)"
            " VALUES (:user_id, :full_name, :email, :password_hash, :role, :verified_at)"
        ),
        {
            "user_id": user_id,
            "full_name": settings.admin_full_name,
            "email": email,
            "password_hash": password_hash,
            "role": UserRole.PLATFORM_ADMIN.value,
            "verified_at": now,
        },
    )
    connection.execute(
        sa.text(
            "INSERT INTO audit_log_entries (entry_id, actor_id, action, details, timestamp)"
            " VALUES (:entry_id, :actor_id, :action, CAST(:details AS JSONB), :timestamp)"
        ),
        {
            "entry_id": uuid4(),
            "actor_id": user_id,
            "action": AuditAction.ADMIN_SEEDED.value,
            "details": json.dumps({"source": "migration"}),
            "timestamp": now,
        },
    )


def downgrade() -> None:
    # Deliberately a no-op: an admin account, once created, carries audit history
    # that must outlive it, so a schema downgrade never deletes it.
    pass
