"""Create the Platform Admin from FINBOT_ADMIN_EMAIL and FINBOT_ADMIN_PASSWORD.

The seed migration (0002) creates the first admin only when the database is
first migrated with those settings in place. This script does the same at any
time, so a deployment that started without them can still get an admin:

    uv run python -m scripts.create_admin

Idempotent. An existing account with that email is promoted to Platform Admin
(its password is left unchanged); otherwise a confirmed admin account is
created. The password must pass the same policy as every user's. Nothing
secret is printed.
"""

from __future__ import annotations

import asyncio
import sys
from datetime import UTC, datetime
from uuid import uuid4

from finbot.config import AdminSeedSettings, load_settings
from finbot.domain.enums import AuditAction, UserRole
from finbot.domain.models.audit import AuditEntry
from finbot.domain.models.user import User
from finbot.domain.password_policy import find_password_violations
from finbot.infrastructure.database.session import build_engine, build_session_factory
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork
from finbot.security.password_hasher import BcryptPasswordHasher


async def create_admin() -> str:
    """Create or promote the admin; returns what was done."""
    seed = AdminSeedSettings()
    password = seed.admin_password.get_secret_value() if seed.admin_password is not None else ""
    if not seed.admin_email or not password:
        raise SystemExit("set FINBOT_ADMIN_EMAIL and FINBOT_ADMIN_PASSWORD in .env first")
    email = seed.admin_email.strip().lower()
    engine = build_engine(load_settings().database_url.get_secret_value())
    try:
        now = datetime.now(UTC)
        async with SqlAlchemyUnitOfWork(build_session_factory(engine)) as unit:
            existing = await unit.users.get_by_email(email, for_update=True)
            if existing is not None:
                if existing.role is UserRole.PLATFORM_ADMIN:
                    return "already an admin"
                await unit.users.save(existing.with_role(UserRole.PLATFORM_ADMIN))
                actor, outcome = existing.user_id, "promoted"
            else:
                violations = find_password_violations(password, email, seed.admin_full_name)
                if violations:
                    raise SystemExit(f"FINBOT_ADMIN_PASSWORD is refused: {violations}")
                hasher = BcryptPasswordHasher(seed.password_hash_rounds)
                admin = User(
                    uuid4(),
                    seed.admin_full_name,
                    email,
                    hasher.hash(password),
                    UserRole.PLATFORM_ADMIN,
                    now,
                    email_verified_at=now,
                )
                await unit.users.add(admin)
                actor, outcome = admin.user_id, "created"
            await unit.audit.record(
                AuditEntry(AuditAction.ADMIN_SEEDED, now, actor, {"source": "script"})
            )
            await unit.commit()
        return outcome
    finally:
        await engine.dispose()


def main() -> None:
    """Run it and say what happened."""
    sys.stdout.write(f"Platform Admin {asyncio.run(create_admin())}.\n")


if __name__ == "__main__":
    main()
