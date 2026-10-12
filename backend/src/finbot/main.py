"""Composition root: the one place that reads configuration and wires implementations.

Run with ``uvicorn finbot.main:create_app --factory``. The factory form means
importing this module has no side effects, so tests build an app with fakes
and never need a real environment.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any

from arq.connections import RedisSettings
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

from finbot.api.account_services import AccountServices, RateLimit, RefreshCookiePolicy
from finbot.api.correlation_middleware import CORRELATION_ID_HEADER, CorrelationIdMiddleware
from finbot.api.dependencies import ACCOUNT_SERVICES_STATE_KEY, HEALTH_PROBES_STATE_KEY
from finbot.api.errors import (
    UnhandledErrorMiddleware,
    register_exception_handlers,
    use_problem_media_type,
)
from finbot.api.routers import auth_router, health_router, profile_router
from finbot.application.authentication_service import AuthenticationService
from finbot.application.consent_service import ConsentService
from finbot.application.email_link_issuer import EmailLinkIssuer, EmailTokenLifetimes
from finbot.application.email_links import EmailLinks
from finbot.application.password_reset_service import PasswordResetService
from finbot.application.profile_service import ProfileService
from finbot.application.registration_service import RegistrationService
from finbot.config import Settings, load_settings
from finbot.domain.models.user import LockoutPolicy
from finbot.infrastructure.clock import SystemClock
from finbot.infrastructure.database.session import build_engine, build_session_factory
from finbot.infrastructure.database.unit_of_work import SqlAlchemyUnitOfWork
from finbot.infrastructure.email.arq_outbox import ArqEmailOutbox
from finbot.infrastructure.health.store_checks import (
    build_neo4j_check,
    build_postgres_check,
    build_qdrant_check,
    build_redis_check,
)
from finbot.infrastructure.health.timed_probe import TimedProbe
from finbot.infrastructure.logging import configure_logging
from finbot.infrastructure.rate_limiting.redis_rate_limiter import RedisRateLimiter
from finbot.interfaces.health_probe import IHealthProbe
from finbot.security.password_hasher import BcryptPasswordHasher
from finbot.security.token_service import JwtTokenService

API_PREFIX = "/api/v1"
APP_TITLE = "FinBot API"
APP_VERSION = "0.1.0"

Closer = Callable[[], Awaitable[Any]]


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


def build_account_services(settings: Settings) -> tuple[AccountServices, list[Closer]]:
    """Wire UC-01 to UC-03 to PostgreSQL, Redis and the email queue.

    Nothing connects here - pools open on first use - so building is cheap and
    cannot fail on an unavailable store. The returned closers release them.
    """
    engine = build_engine(settings.database_url.get_secret_value())
    session_factory = build_session_factory(engine)

    def unit_of_work() -> SqlAlchemyUnitOfWork:
        return SqlAlchemyUnitOfWork(session_factory)

    redis = Redis.from_url(settings.redis_url)
    outbox = ArqEmailOutbox(RedisSettings.from_dsn(settings.redis_url))
    clock = SystemClock()
    hasher = BcryptPasswordHasher(rounds=settings.password_hash_rounds)
    tokens = JwtTokenService(
        settings.jwt_secret.get_secret_value(),
        timedelta(minutes=settings.access_token_ttl_minutes),
    )
    refresh_ttl = timedelta(days=settings.refresh_token_ttl_days)
    link_issuer = EmailLinkIssuer(
        tokens=tokens,
        links=EmailLinks(settings.frontend_base_url),
        lifetimes=EmailTokenLifetimes(
            verification=timedelta(hours=settings.email_verification_ttl_hours),
            password_reset=timedelta(minutes=settings.password_reset_ttl_minutes),
        ),
    )
    services = AccountServices(
        registration=RegistrationService(
            unit_of_work=unit_of_work,
            clock=clock,
            hasher=hasher,
            tokens=tokens,
            outbox=outbox,
            link_issuer=link_issuer,
        ),
        authentication=AuthenticationService(
            unit_of_work=unit_of_work,
            clock=clock,
            hasher=hasher,
            tokens=tokens,
            lockout=LockoutPolicy(
                max_consecutive_failures=settings.lockout_max_failures,
                lock_duration=timedelta(minutes=settings.lockout_minutes),
            ),
            refresh_ttl=refresh_ttl,
        ),
        password_reset=PasswordResetService(
            unit_of_work=unit_of_work,
            clock=clock,
            hasher=hasher,
            tokens=tokens,
            outbox=outbox,
            link_issuer=link_issuer,
        ),
        profile=ProfileService(
            unit_of_work=unit_of_work,
            clock=clock,
            hasher=hasher,
            tokens=tokens,
            outbox=outbox,
            link_issuer=link_issuer,
            refresh_ttl=refresh_ttl,
        ),
        consent=ConsentService(unit_of_work=unit_of_work, clock=clock),
        rate_limiter=RedisRateLimiter(redis),
        rate_limit=RateLimit(
            attempts=settings.auth_rate_limit_attempts,
            window_seconds=settings.auth_rate_limit_window_seconds,
        ),
        refresh_cookie=RefreshCookiePolicy(
            secure=settings.refresh_cookie_secure,
            max_age_seconds=int(refresh_ttl.total_seconds()),
        ),
    )
    return services, [outbox.close, redis.aclose, engine.dispose]


def create_app(
    settings: Settings | None = None,
    health_probes: Sequence[IHealthProbe] | None = None,
    account_services: AccountServices | None = None,
) -> FastAPI:
    """Build the API. Arguments exist so tests can inject settings and fakes."""
    resolved = settings if settings is not None else load_settings()
    configure_logging(level=resolved.log_level.value, renders_json=resolved.renders_json_logs)
    closers: list[Closer] = []
    if account_services is None:
        account_services, closers = build_account_services(resolved)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        for close in closers:
            await close()

    app = FastAPI(
        title=APP_TITLE,
        version=APP_VERSION,
        openapi_url=f"{API_PREFIX}/openapi.json",
        lifespan=lifespan,
    )
    setattr(
        app.state,
        HEALTH_PROBES_STATE_KEY,
        list(health_probes) if health_probes is not None else build_health_probes(resolved),
    )
    setattr(app.state, ACCOUNT_SERVICES_STATE_KEY, account_services)
    register_exception_handlers(app)
    for router in (health_router.router, auth_router.router, profile_router.router):
        app.include_router(router, prefix=API_PREFIX)
    generate_openapi = app.openapi
    app.openapi = lambda: use_problem_media_type(generate_openapi())  # type: ignore[method-assign]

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
