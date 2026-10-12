"""Composition root: the one place that reads configuration and wires implementations.

Run with ``uvicorn finbot.main:create_app --factory``. The factory form means
importing this module has no side effects, so tests build an app with fakes
and never need a real environment.
"""

from __future__ import annotations

from collections.abc import Sequence

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from finbot.api.correlation_middleware import CORRELATION_ID_HEADER, CorrelationIdMiddleware
from finbot.api.dependencies import HEALTH_PROBES_STATE_KEY
from finbot.api.errors import UnhandledErrorMiddleware, register_exception_handlers
from finbot.api.routers import health_router
from finbot.config import Settings, load_settings
from finbot.infrastructure.health.store_checks import (
    build_neo4j_check,
    build_postgres_check,
    build_qdrant_check,
    build_redis_check,
)
from finbot.infrastructure.health.timed_probe import TimedProbe
from finbot.infrastructure.logging import configure_logging
from finbot.interfaces.health_probe import IHealthProbe

API_PREFIX = "/api/v1"
APP_TITLE = "FinBot API"
APP_VERSION = "0.1.0"


def build_health_probes(settings: Settings) -> list[IHealthProbe]:
    """One probe per store the twelve use cases depend on."""
    timeout = settings.health_probe_timeout_seconds
    return [
        TimedProbe(
            "postgres", build_postgres_check(settings.database_url.get_secret_value()), timeout
        ),
        TimedProbe("redis", build_redis_check(settings.redis_url), timeout),
        TimedProbe("qdrant", build_qdrant_check(settings.qdrant_url), timeout),
        TimedProbe(
            "neo4j",
            build_neo4j_check(
                settings.neo4j_uri, settings.neo4j_user, settings.neo4j_password.get_secret_value()
            ),
            timeout,
        ),
    ]


def create_app(
    settings: Settings | None = None,
    health_probes: Sequence[IHealthProbe] | None = None,
) -> FastAPI:
    """Build the API. Arguments exist so tests can inject settings and fakes."""
    resolved = settings if settings is not None else load_settings()
    configure_logging(level=resolved.log_level.value, renders_json=resolved.renders_json_logs)

    app = FastAPI(title=APP_TITLE, version=APP_VERSION, openapi_url=f"{API_PREFIX}/openapi.json")
    setattr(
        app.state,
        HEALTH_PROBES_STATE_KEY,
        list(health_probes) if health_probes is not None else build_health_probes(resolved),
    )
    register_exception_handlers(app)
    app.include_router(health_router.router, prefix=API_PREFIX)

    # Starlette wraps in reverse order: the last middleware added runs first.
    app.add_middleware(UnhandledErrorMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[CORRELATION_ID_HEADER],
    )
    app.add_middleware(CorrelationIdMiddleware)
    return app
