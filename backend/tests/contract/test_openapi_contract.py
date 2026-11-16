"""Schemathesis fuzzes every documented endpoint against the app's own OpenAPI schema.

Each new router is covered automatically: nothing here lists endpoints, so a
response that drifts from its declared model fails before the frontend sees it.
"""

from __future__ import annotations

from typing import Any

import pytest
import schemathesis

from finbot.api.account_services import RateLimit
from finbot.api.routers.transaction_router import CSV_MEDIA_TYPE, XLSX_MEDIA_TYPE
from finbot.main import create_app
from finbot.services.document_intelligence.page_renderer import SUPPORTED_MIME_TYPES
from tests.conftest import FakeProbe, make_test_settings
from tests.fakes.harness import build_harness

# Real services over in-memory stores. The limit is raised so the fuzzer explores
# every endpoint's behaviour rather than mostly meeting 429s.
_HARNESS = build_harness()
_app = create_app(
    make_test_settings(),
    health_probes=[FakeProbe("postgres"), FakeProbe("redis")],
    account_services=_HARNESS.account_services(RateLimit(10_000, 600)),
    document_services=_HARNESS.document_services(RateLimit(10_000, 600)),
    reconciliation_services=_HARNESS.reconciliation_services(RateLimit(10_000, 600)),
    tax_services=_HARNESS.tax_services(RateLimit(10_000, 600)),
    admin_services=_HARNESS.admin_services(),
)

pytestmark = pytest.mark.contract

# Uploads are raw file bodies (see document_router); send them as Schemathesis sends any binary.
schemathesis.serializer.alias(
    [*sorted(SUPPORTED_MIME_TYPES), CSV_MEDIA_TYPE, XLSX_MEDIA_TYPE], "application/octet-stream"
)

schema = schemathesis.openapi.from_asgi("/api/v1/openapi.json", _app)


@schema.parametrize()
def test_api_conforms_to_its_openapi_schema(case: schemathesis.Case[Any]) -> None:
    case.call_and_validate()
