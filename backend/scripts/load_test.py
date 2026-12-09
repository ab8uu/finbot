"""Load test for the API (M6): many signed-in users using FinBot at once.

``prepare`` creates the test users (confirmed, consenting) straight in the
database and signs each an access token with the server's own key, as a
login would, so the run measures the API rather than the login throttle.
Locust then plays each user doing what the UI does while someone works:
open their profile and chat list, open a chat, list their documents, imports
and reconciliation runs, look at the calculation types and poll a document. Questions and
calculations are left out: they go through the queue and the language
model, whose cost and latency the realistic evaluation measures instead.

Usage (from backend/, the root .env exported, the stack up with the API on :8000):
    uv run --group load python -m scripts.load_test prepare --users 50
    uv run --group load locust -f scripts/load_test.py --headless -u 50 -r 10 -t 2m
        --host http://127.0.0.1:8000 --csv ../docs/evaluation/m6-load    (one command)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from locust import HttpUser, between, task

TOKENS = Path(__file__).resolve().parents[1] / "var" / "load-test-tokens.json"
API = "/api/v1"


class FinBotUser(HttpUser):
    """One signed-in user moving between FinBot's pages."""

    wait_time = between(1, 3)

    def on_start(self) -> None:
        """Take one of the prepared users."""
        tokens = json.loads(TOKENS.read_text(encoding="utf-8"))
        self.client.headers["Authorization"] = f"Bearer {random.choice(tokens)}"  # noqa: S311
        self.document_ids: list[str] = []

    @task(3)
    def documents(self) -> None:
        """The documents page, which polls while one is being read."""
        response = self.client.get(f"{API}/documents", name="documents")
        if response.ok:
            self.document_ids = [d["document_id"] for d in response.json()]

    @task(2)
    def a_document(self) -> None:
        """A document's review page."""
        if self.document_ids:
            document_id = random.choice(self.document_ids)  # noqa: S311
            self.client.get(f"{API}/documents/{document_id}", name="documents/{id}")

    @task(2)
    def imports(self) -> None:
        """The record imports page."""
        self.client.get(f"{API}/transaction-imports", name="transaction-imports")

    @task(2)
    def runs(self) -> None:
        """The reconciliation runs page."""
        self.client.get(f"{API}/reconciliation-runs", name="reconciliation-runs")

    @task(1)
    def profile(self) -> None:
        """The profile page."""
        self.client.get(f"{API}/profile", name="profile")

    @task(4)
    def chats(self) -> None:
        """The chat sidebar, which every signed-in page shows."""
        response = self.client.get(f"{API}/conversations", name="conversations")
        if response.ok:
            self.conversation_ids = [c["conversation_id"] for c in response.json()]

    @task(3)
    def a_chat(self) -> None:
        """Opening a chat: its questions and answers, and the documents attached to it."""
        if getattr(self, "conversation_ids", None):
            conversation_id = random.choice(self.conversation_ids)  # noqa: S311
            self.client.get(
                f"{API}/tax-conversations/{conversation_id}", name="tax-conversations/{id}"
            )
            self.client.get(
                f"{API}/conversations/{conversation_id}/items", name="conversations/{id}/items"
            )

    @task(1)
    def calculation_types(self) -> None:
        """The calculate page."""
        self.client.get(f"{API}/tax-calculation-types", name="tax-calculation-types")


async def prepare(users: int) -> None:
    """Create ``users`` confirmed, consenting users and write their access tokens."""
    from finbot.config import load_settings  # noqa: PLC0415 - only the prepare step needs them
    from finbot.domain.enums import UserRole  # noqa: PLC0415
    from finbot.domain.models.tax import Conversation  # noqa: PLC0415
    from finbot.domain.models.user import User  # noqa: PLC0415
    from finbot.infrastructure.database.session import (  # noqa: PLC0415
        build_engine,
        build_session_factory,
    )
    from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork  # noqa: PLC0415
    from finbot.security.token_service import JwtTokenService  # noqa: PLC0415

    settings = load_settings()
    engine = build_engine(settings.database_url.get_secret_value())
    session_factory = build_session_factory(engine)
    signer = JwtTokenService(settings.jwt_secret.get_secret_value(), timedelta(hours=2))
    now = datetime.now(UTC)
    tokens = []
    async with SqlAlchemyUnitOfWork(session_factory) as unit:
        for index in range(users):
            user = User(
                uuid4(),
                f"Load Test {index}",
                f"load.{uuid4().hex[:12]}@example.test",
                "not-a-password-hash",  # cannot log in; uses the signed token only
                UserRole.CITIZEN,
                now,
                email_verified_at=now,
            ).with_consent(now)
            await unit.users.add(user)
            # Two titled chats each, so opening the chat list and a chat reads real rows.
            for title in ("Salary tax 2026", "Freelance income"):
                await unit.tax.add_conversation(
                    Conversation(uuid4(), user.user_id, now, now, title=title)
                )
            issued = signer.issue_access_token(
                user.user_id, user.role, email_verified=True, now=now
            )
            tokens.append(issued.token)
        await unit.commit()
    await engine.dispose()
    TOKENS.parent.mkdir(parents=True, exist_ok=True)
    TOKENS.write_text(json.dumps(tokens), encoding="utf-8")
    sys.stdout.write(f"{users} load-test users ready; tokens in {TOKENS}\n")


if __name__ == "__main__":
    arguments = argparse.ArgumentParser()
    commands = arguments.add_subparsers(dest="command", required=True)
    prepare_command = commands.add_parser("prepare")
    prepare_command.add_argument("--users", type=int, default=50)
    options = arguments.parse_args()
    asyncio.run(prepare(options.users))
