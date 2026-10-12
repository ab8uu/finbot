"""Schemathesis fuzzes every documented endpoint against the app's own OpenAPI schema.

Each new router is covered automatically: nothing here lists endpoints, so a
response that drifts from its declared model fails before the frontend sees it.
"""

from __future__ import annotations

from typing import Any

import pytest
import schemathesis
from pydantic import SecretStr

from finbot.config import Environment, Settings
from finbot.main import create_app
from tests.conftest import TEST_DATABASE_URL, TEST_NEO4J_PASSWORD, FakeProbe

_settings = Settings(
    _env_file=None,
    environment=Environment.TEST,
    database_url=SecretStr(TEST_DATABASE_URL),
    neo4j_password=SecretStr(TEST_NEO4J_PASSWORD),
)
_app = create_app(_settings, health_probes=[FakeProbe("postgres"), FakeProbe("redis")])

pytestmark = pytest.mark.contract

schema = schemathesis.openapi.from_asgi("/api/v1/openapi.json", _app)


@schema.parametrize()
def test_api_conforms_to_its_openapi_schema(case: schemathesis.Case[Any]) -> None:
    case.call_and_validate()
