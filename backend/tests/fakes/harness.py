"""Real application services wired to in-memory fakes.

Shared by the application-service tests and the API tests, so both exercise
exactly the same wiring.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from finbot.api.account_services import AccountServices, RateLimit, RefreshCookiePolicy
from finbot.api.admin_services import AdminServices
from finbot.api.document_services import DocumentServices
from finbot.api.reconciliation_services import ReconciliationServices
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
from finbot.application.password_reset_service import PasswordResetService
from finbot.application.profile_service import ProfileService
from finbot.application.registration_service import RegisterCommand, RegistrationService
from finbot.application.statement_import_service import StatementImportService
from finbot.application.tax_calculation_service import TaxCalculationService
from finbot.application.tax_question_service import TaxQuestionService
from finbot.domain.enums import UserRole
from finbot.domain.models.user import LockoutPolicy, User
from finbot.infrastructure.crypto.envelope_cipher import AesGcmEnvelopeCipher
from finbot.infrastructure.crypto.identifier_digest import HmacIdentifierProtector
from finbot.interfaces.email_outbox import EmailKind
from finbot.security.password_screen import PasswordScreen
from finbot.security.token_service import JwtTokenService
from finbot.services.document_intelligence.field_protection import FieldProtector
from finbot.services.reasoning.rule_registry import RuleRegistry
from tests.fakes.admin_fakes import FakeSpendLedger, InMemoryAdminQueries
from tests.fakes.collaborators import (
    CountingHasher,
    FakeClock,
    FakeRateLimiter,
    RecordingOutbox,
)
from tests.fakes.document_fakes import InMemoryBlobStore, RecordingJobQueue
from tests.fakes.in_memory_unit_of_work import InMemoryStore, InMemoryUnitOfWork

START = datetime(2026, 10, 12, 9, 0, tzinfo=UTC)
FRONTEND = "https://finbot.example.test"
PASSWORD = "Tangerine-Falcon-42"
NEW_PASSWORD = "Copper-Lantern-77"
LOCKOUT = LockoutPolicy(max_consecutive_failures=5, lock_duration=timedelta(minutes=15))
REFRESH_TTL = timedelta(days=7)
AUTH_RATE_LIMIT = RateLimit(attempts=20, window_seconds=600)
REVIEW_THRESHOLD = 0.85
LIFETIMES = EmailTokenLifetimes(
    verification=timedelta(hours=24), password_reset=timedelta(minutes=30)
)


@dataclass
class Harness:
    store: InMemoryStore
    clock: FakeClock
    outbox: RecordingOutbox
    hasher: CountingHasher
    tokens: JwtTokenService
    registration: RegistrationService
    authentication: AuthenticationService
    password_reset: PasswordResetService
    profile: ProfileService
    consent: ConsentService
    closure: AccountClosureService
    rate_limiter: FakeRateLimiter
    blobs: InMemoryBlobStore
    job_queue: RecordingJobQueue
    cipher: AesGcmEnvelopeCipher
    documents: DocumentService
    field_protector: FieldProtector
    document_queries: DocumentQueryService
    document_review: DocumentReviewService

    def account_services(self, rate_limit: RateLimit = AUTH_RATE_LIMIT) -> AccountServices:
        """The same services, packaged for ``create_app``; cookies are not Secure over http."""
        return AccountServices(
            registration=self.registration,
            authentication=self.authentication,
            password_reset=self.password_reset,
            profile=self.profile,
            consent=self.consent,
            closure=self.closure,
            rate_limiter=self.rate_limiter,
            rate_limit=rate_limit,
            refresh_cookie=RefreshCookiePolicy(
                secure=False, max_age_seconds=int(REFRESH_TTL.total_seconds())
            ),
        )

    def document_services(self, upload_limit: RateLimit = AUTH_RATE_LIMIT) -> DocumentServices:
        """The document services, packaged for ``create_app``."""
        return DocumentServices(
            documents=self.documents,
            queries=self.document_queries,
            review=self.document_review,
            rate_limiter=self.rate_limiter,
            upload_limit=upload_limit,
        )

    def reconciliation_services(
        self, import_limit: RateLimit = AUTH_RATE_LIMIT
    ) -> ReconciliationServices:
        """The M3 services over this harness's stores, packaged for ``create_app``."""
        from tests.fakes.reconciliation import ReconciliationHarness  # noqa: PLC0415 - a cycle

        m3 = ReconciliationHarness(self)
        return ReconciliationServices(
            imports=m3.imports,
            runs=m3.runs,
            queries=m3.queries,
            findings=m3.findings,
            statements=StatementImportService(queries=self.document_queries, imports=m3.imports),
            rate_limiter=self.rate_limiter,
            import_limit=import_limit,
        )

    def tax_services(self, question_limit: RateLimit = AUTH_RATE_LIMIT) -> TaxServices:
        """The M5 services over this harness's stores, packaged for ``create_app``."""
        return TaxServices(
            questions=TaxQuestionService(
                unit_of_work=self.unit_of_work,
                cipher=self.cipher,
                job_queue=self.job_queue,
                clock=self.clock,
            ),
            conversations=ConversationService(unit_of_work=self.unit_of_work, clock=self.clock),
            calculations=TaxCalculationService(
                unit_of_work=self.unit_of_work,
                job_queue=self.job_queue,
                clock=self.clock,
                rules=RuleRegistry(),
            ),
            rate_limiter=self.rate_limiter,
            question_limit=question_limit,
        )

    def admin_services(self) -> AdminServices:
        """The admin dashboard over this harness's store, packaged for ``create_app``."""
        return AdminServices(
            admin=AdminService(
                unit_of_work=self.unit_of_work,
                queries=InMemoryAdminQueries(self.store),
                spend=FakeSpendLedger(),
                rules=RuleRegistry(),
                clock=self.clock,
            )
        )

    def unit_of_work(self) -> InMemoryUnitOfWork:
        """A unit of work over this harness's store, as the services use."""
        return InMemoryUnitOfWork(self.store)

    def user_by_email(self, email: str) -> User:
        return next(u for u in self.store.state.users.values() if u.email == email)

    async def register(
        self, email: str = "areeb@example.test", role: UserRole = UserRole.CITIZEN
    ) -> User:
        await self.registration.register(RegisterCommand("Areeb Khokhar", email, PASSWORD, role))
        return self.user_by_email(email.strip().lower())

    async def register_verified(self, email: str = "areeb@example.test") -> User:
        await self.register(email)
        await self.registration.confirm_email(self.outbox.token_in_last(EmailKind.VERIFY_EMAIL))
        return self.user_by_email(email)

    async def register_with_consent(self, email: str = "areeb@example.test") -> User:
        """A confirmed account that may upload documents (UC-04 precondition 2)."""
        user = await self.register_verified(email)
        return await self.consent.grant(user.user_id)


def build_harness() -> Harness:
    """A fresh, empty system: no users, no email sent, clock at ``START``."""
    store = InMemoryStore()
    clock = FakeClock(START)
    outbox = RecordingOutbox()
    hasher = CountingHasher()
    # Real guessability scoring; no breach lookups leave a test.
    password_screen = PasswordScreen(check_breaches=False)
    tokens = JwtTokenService("t" * 32, timedelta(minutes=15))

    def unit_of_work() -> InMemoryUnitOfWork:
        return InMemoryUnitOfWork(store)

    issuer = EmailLinkIssuer(tokens=tokens, links=EmailLinks(FRONTEND), lifetimes=LIFETIMES)
    blobs = InMemoryBlobStore()
    job_queue = RecordingJobQueue()
    cipher = AesGcmEnvelopeCipher(b"m" * 32)
    field_protector = FieldProtector(identifiers=HmacIdentifierProtector(b"i" * 32), cipher=cipher)
    return Harness(
        store=store,
        clock=clock,
        outbox=outbox,
        hasher=hasher,
        tokens=tokens,
        registration=RegistrationService(
            unit_of_work=unit_of_work,
            clock=clock,
            hasher=hasher,
            password_screen=password_screen,
            tokens=tokens,
            outbox=outbox,
            link_issuer=issuer,
        ),
        authentication=AuthenticationService(
            unit_of_work=unit_of_work,
            clock=clock,
            hasher=hasher,
            tokens=tokens,
            lockout=LOCKOUT,
            refresh_ttl=REFRESH_TTL,
        ),
        password_reset=PasswordResetService(
            unit_of_work=unit_of_work,
            clock=clock,
            hasher=hasher,
            password_screen=password_screen,
            tokens=tokens,
            outbox=outbox,
            link_issuer=issuer,
        ),
        profile=ProfileService(
            unit_of_work=unit_of_work,
            clock=clock,
            hasher=hasher,
            password_screen=password_screen,
            tokens=tokens,
            outbox=outbox,
            link_issuer=issuer,
            refresh_ttl=REFRESH_TTL,
        ),
        consent=ConsentService(
            unit_of_work=unit_of_work,
            clock=clock,
            participants=[DocumentConsentParticipant(blobs)],
        ),
        closure=AccountClosureService(
            unit_of_work=unit_of_work,
            clock=clock,
            hasher=hasher,
            outbox=outbox,
            participants=[DocumentConsentParticipant(blobs)],
        ),
        rate_limiter=FakeRateLimiter(),
        blobs=blobs,
        job_queue=job_queue,
        cipher=cipher,
        documents=DocumentService(
            unit_of_work=unit_of_work,
            blob_store=blobs,
            cipher=cipher,
            job_queue=job_queue,
            clock=clock,
        ),
        field_protector=field_protector,
        document_queries=DocumentQueryService(
            unit_of_work=unit_of_work,
            blob_store=blobs,
            cipher=cipher,
            presenter=FieldPresenter(field_protector=field_protector, cipher=cipher),
            confidence_threshold=REVIEW_THRESHOLD,
        ),
        document_review=DocumentReviewService(
            unit_of_work=unit_of_work,
            cipher=cipher,
            field_protector=field_protector,
            clock=clock,
        ),
    )
