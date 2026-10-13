"""Write the API's OpenAPI schema to backend/openapi.json.

The frontend generates its TypeScript types from this file (``pnpm gen:api``),
and CI re-exports it and fails on any diff, so client and server types cannot
drift apart silently.

Usage (from backend/): uv run python -m scripts.export_openapi
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from pydantic import SecretStr

from finbot.config import Environment, Settings
from finbot.main import create_app

OUTPUT = Path(__file__).resolve().parents[1] / "openapi.json"
# The schema does not depend on configuration, but building the app requires
# settings; placeholders keep the export runnable with no environment at all.
# Nothing connects while the app is built, so the URL never has to resolve.
_PLACEHOLDER = SecretStr("schema-export-placeholder-of-32-bytes-or-more")
_PLACEHOLDER_DATABASE_URL = SecretStr("postgresql+asyncpg://export:export@localhost/export")
_FASTEST_BCRYPT_ROUNDS = 4
_PLACEHOLDER_MASTER_KEY = SecretStr("ZXhwb3J0LXBsYWNlaG9sZGVyLW1hc3Rlci1rZXktMzI=")


def main() -> None:
    """Build the app without touching any store and write its schema."""
    settings = Settings(
        _env_file=None,
        environment=Environment.TEST,
        database_url=_PLACEHOLDER_DATABASE_URL,
        neo4j_password=_PLACEHOLDER,
        jwt_secret=_PLACEHOLDER,
        document_master_key=_PLACEHOLDER_MASTER_KEY,
        identifier_hmac_key=_PLACEHOLDER,
        password_hash_rounds=_FASTEST_BCRYPT_ROUNDS,
    )
    schema = create_app(settings, health_probes=[]).openapi()
    OUTPUT.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    sys.stdout.write(f"wrote {OUTPUT}\n")


if __name__ == "__main__":
    main()
