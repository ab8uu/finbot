"""Composition root: the one place that reads configuration and wires implementations.

Run with ``uvicorn finbot.main:create_app --factory``. The factory form means
importing this module has no side effects, so tests build an app with fakes
and never need a real environment.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta
from importlib.metadata import version
from typing import Any

from arq.connections import RedisSettings
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis

from finbot.api.account_services import AccountServices, RateLimit, RefreshCookiePolicy
from finbot.api.admin_services import AdminServices
from finbot.api.correlation_middleware import CORRELATION_ID_HEADER, CorrelationIdMiddleware
from finbot.api.dependencies import (
    ACCOUNT_SERVICES_STATE_KEY,
    ADMIN_SERVICES_STATE_KEY,
    DOCUMENT_SERVICES_STATE_KEY,
    HEALTH_PROBES_STATE_KEY,
    RECONCILIATION_SERVICES_STATE_KEY,
    TAX_SERVICES_STATE_KEY,
)
from finbot.api.document_services import DocumentServices
from finbot.api.errors import (
    UnhandledErrorMiddleware,
    register_exception_handlers,
    use_problem_media_type,
)
from finbot.api.reconciliation_services import ReconciliationServices
from finbot.api.routers import (
    admin_router,
    auth_router,
    document_router,
    health_router,
    profile_router,
    reconciliation_router,
    tax_router,
    transaction_router,
)
from finbot.api.tax_services import TaxServices
from finbot.application.account_closure_service import AccountClosureService
from finbot.application.admin_service import AdminService
from finbot.application.authentication_service import AuthenticationService
from finbot.application.consent_service import ConsentService
from finbot.application.conversation_service import ConversationService
from finbot.application.document_consent_participant import DocumentConsentParticipant
from finbot.application.document_query_service import DocumentQueryService
from finbot.application.document_review_service import DocumentReviewService
from finbot.application.document_service import DocumentService
from finbot.application.document_views import FieldPresenter
from finbot.application.email_link_issuer import EmailLinkIssuer, EmailTokenLifetimes
from finbot.application.email_links import EmailLinks
from finbot.application.finding_service import FindingService
from finbot.application.password_reset_service import PasswordResetService
from finbot.application.profile_service import ProfileService
from finbot.application.reconciliation_consent_participants import (
    FindingConsentParticipant,
    TransactionConsentParticipant,
)
from finbot.application.reconciliation_service import ReconciliationService
from finbot.application.reconciliation_views import ReconciliationQueryService
from finbot.application.registration_service import RegistrationService
from finbot.application.statement_import_service import StatementImportService
from finbot.application.tax_calculation_service import TaxCalculationService
from finbot.application.tax_consent_participant import TaxConsentParticipant
from finbot.application.tax_question_service import TaxQuestionService
from finbot.application.transaction_import_service import TransactionImportService
from finbot.config import Settings, load_settings
from finbot.domain.models.user import LockoutPolicy
from finbot.infrastructure.clock import SystemClock
from finbot.infrastructure.crypto.envelope_cipher import AesGcmEnvelopeCipher
from finbot.infrastructure.crypto.identifier_digest import HmacIdentifierProtector
from finbot.infrastructure.database.admin_queries import SqlAdminQueries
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
from finbot.infrastructure.llm.spend_ledger import FileSpendLedger
from finbot.infrastructure.logging import configure_logging
from finbot.infrastructure.metrics import exposition
from finbot.infrastructure.queue.arq_job_queue import ArqJobQueue
from finbot.infrastructure.rate_limiting.redis_rate_limiter import RedisRateLimiter
from finbot.infrastructure.storage.filesystem_blob_store import FilesystemBlobStore
from finbot.interfaces.consent_withdrawal import IConsentWithdrawalParticipant
from finbot.interfaces.health_probe import IHealthProbe
from finbot.interfaces.human_check import IHumanCheck, NoHumanCheck
from finbot.security.password_hasher import BcryptPasswordHasher
from finbot.security.password_screen import PasswordScreen
from finbot.security.recaptcha import RecaptchaHumanCheck
from finbot.security.token_service import JwtTokenService
from finbot.services.document_intelligence.field_protection import FieldProtector
from finbot.services.reasoning.rule_registry import RuleRegistry

API_PREFIX = "/api/v1"
APP_TITLE = "FinBot API"
# The version in pyproject.toml, bumped with each release (CHANGELOG.md).
APP_VERSION = version("finbot")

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


@dataclass(frozen=True, slots=True)
class Services:
    """Every application service the API serves, wired to shared stores."""

    accounts: AccountServices
    documents: DocumentServices
    reconciliation: ReconciliationServices
    tax: TaxServices
    admin: AdminServices


def build_services(settings: Settings) -> tuple[Services, list[Closer]]:
    """Wire UC-01 to UC-11 to PostgreSQL, Redis, the blob volume and the queues.

    Nothing connects here - pools open on first use - so building is cheap and
    cannot fail on an unavailable store. The returned closers release them.
    """
    engine = build_engine(settings.database_url.get_secret_value())
    session_factory = build_session_factory(engine)

    def unit_of_work() -> SqlAlchemyUnitOfWork:
        return SqlAlchemyUnitOfWork(session_factory)

    redis = Redis.from_url(settings.redis_url)
    queue_settings = RedisSettings.from_dsn(settings.redis_url)
    outbox = ArqEmailOutbox(queue_settings)
    job_queue = ArqJobQueue(queue_settings)
    rate_limiter = RedisRateLimiter(redis)
    clock = SystemClock()
    blobs = FilesystemBlobStore(settings.blob_storage_path)
    cipher = AesGcmEnvelopeCipher(settings.document_master_key_bytes)
    identifier_key = settings.identifier_hmac_key.get_secret_value().encode()
    field_protector = FieldProtector(
        identifiers=HmacIdentifierProtector(identifier_key), cipher=cipher
    )
    hasher = BcryptPasswordHasher(rounds=settings.password_hash_rounds)
    password_screen = PasswordScreen(check_breaches=settings.password_breach_check)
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
    rate_limit = RateLimit(
        attempts=settings.auth_rate_limit_attempts,
        window_seconds=settings.auth_rate_limit_window_seconds,
    )
    human_check: IHumanCheck = (
        NoHumanCheck()
        if settings.recaptcha_secret_key is None
        else RecaptchaHumanCheck(settings.recaptcha_secret_key.get_secret_value())
    )
    # Everyone who holds a user's data, for consent withdrawal and account deletion alike.
    data_owners: list[IConsentWithdrawalParticipant] = [
        DocumentConsentParticipant(blobs),
        TransactionConsentParticipant(blobs),
        FindingConsentParticipant(),
        TaxConsentParticipant(),
    ]
    accounts = AccountServices(
        human_check=human_check,
        registration=RegistrationService(
            unit_of_work=unit_of_work,
            clock=clock,
            hasher=hasher,
            password_screen=password_screen,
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
            password_screen=password_screen,
            tokens=tokens,
            outbox=outbox,
            link_issuer=link_issuer,
        ),
        profile=ProfileService(
            unit_of_work=unit_of_work,
            clock=clock,
            hasher=hasher,
            password_screen=password_screen,
            tokens=tokens,
            outbox=outbox,
            link_issuer=link_issuer,
            refresh_ttl=refresh_ttl,
        ),
        consent=ConsentService(unit_of_work=unit_of_work, clock=clock, participants=data_owners),
        closure=AccountClosureService(
            unit_of_work=unit_of_work,
            clock=clock,
            hasher=hasher,
            outbox=outbox,
            participants=data_owners,
        ),
        rate_limiter=rate_limiter,
        rate_limit=rate_limit,
        refresh_cookie=RefreshCookiePolicy(
            secure=settings.refresh_cookie_secure,
            max_age_seconds=int(refresh_ttl.total_seconds()),
        ),
    )
    documents = DocumentServices(
        documents=DocumentService(
            unit_of_work=unit_of_work,
            blob_store=blobs,
            cipher=cipher,
            job_queue=job_queue,
            clock=clock,
        ),
        queries=DocumentQueryService(
            unit_of_work=unit_of_work,
            blob_store=blobs,
            cipher=cipher,
            presenter=FieldPresenter(field_protector=field_protector, cipher=cipher),
            confidence_threshold=settings.extraction_confidence_threshold,
        ),
        review=DocumentReviewService(
            unit_of_work=unit_of_work,
            cipher=cipher,
            field_protector=field_protector,
            clock=clock,
        ),
        rate_limiter=rate_limiter,
        upload_limit=rate_limit,
    )
    imports = TransactionImportService(
        unit_of_work=unit_of_work,
        blob_store=blobs,
        cipher=cipher,
        job_queue=job_queue,
        clock=clock,
    )
    reconciliation = ReconciliationServices(
        imports=imports,
        runs=ReconciliationService(unit_of_work=unit_of_work, job_queue=job_queue, clock=clock),
        queries=ReconciliationQueryService(unit_of_work=unit_of_work, cipher=cipher),
        findings=FindingService(unit_of_work=unit_of_work, cipher=cipher, clock=clock),
        statements=StatementImportService(queries=documents.queries, imports=imports),
        rate_limiter=rate_limiter,
        import_limit=rate_limit,
    )
    tax = TaxServices(
        questions=TaxQuestionService(
            unit_of_work=unit_of_work, cipher=cipher, job_queue=job_queue, clock=clock
        ),
        conversations=ConversationService(unit_of_work=unit_of_work, clock=clock),
        calculations=TaxCalculationService(
            unit_of_work=unit_of_work, job_queue=job_queue, clock=clock, rules=RuleRegistry()
        ),
        rate_limiter=rate_limiter,
        question_limit=RateLimit(
            attempts=settings.tax_question_rate_limit_attempts,
            window_seconds=settings.tax_question_rate_limit_window_seconds,
        ),
    )
    admin = AdminServices(
        admin=AdminService(
            unit_of_work=unit_of_work,
            queries=SqlAdminQueries(session_factory),
            spend=FileSpendLedger(settings.llm_spend_ledger, settings.llm_budget_usd),
            rules=RuleRegistry(),
            clock=clock,
        )
    )
    closers: list[Closer] = [outbox.close, job_queue.close, redis.aclose, engine.dispose]
    services = Services(
        accounts=accounts,
        documents=documents,
        reconciliation=reconciliation,
        tax=tax,
        admin=admin,
    )
    return services, closers


def create_app(
    settings: Settings | None = None,
    *,
    health_probes: Sequence[IHealthProbe] | None = None,
    account_services: AccountServices | None = None,
    document_services: DocumentServices | None = None,
    reconciliation_services: ReconciliationServices | None = None,
    tax_services: TaxServices | None = None,
    admin_services: AdminServices | None = None,
) -> FastAPI:
    """Build the API. Arguments exist so tests can inject settings and fakes."""
    resolved = settings if settings is not None else load_settings()
    configure_logging(level=resolved.log_level.value, renders_json=resolved.renders_json_logs)
    closers: list[Closer] = []
    given = (
        account_services,
        document_services,
        reconciliation_services,
        tax_services,
        admin_services,
    )
    if any(services is None for services in given):
        built, closers = build_services(resolved)
        account_services = account_services or built.accounts
        document_services = document_services or built.documents
        reconciliation_services = reconciliation_services or built.reconciliation
        tax_services = tax_services or built.tax
        admin_services = admin_services or built.admin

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
    setattr(app.state, DOCUMENT_SERVICES_STATE_KEY, document_services)
    setattr(app.state, RECONCILIATION_SERVICES_STATE_KEY, reconciliation_services)
    setattr(app.state, TAX_SERVICES_STATE_KEY, tax_services)
    setattr(app.state, ADMIN_SERVICES_STATE_KEY, admin_services)
    register_exception_handlers(app)
    routers = (
        health_router,
        auth_router,
        profile_router,
        document_router,
        transaction_router,
        reconciliation_router,
        tax_router,
        admin_router,
    )
    for router in (module.router for module in routers):
        app.include_router(router, prefix=API_PREFIX)

    @app.get("/metrics", include_in_schema=False)
    async def metrics() -> Response:
        # Outside /api: Caddy never routes it, so only the compose network reaches it.
        body, content_type = exposition()
        return Response(body, media_type=content_type)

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
