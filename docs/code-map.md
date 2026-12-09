# FinBot code map

Where every part of FinBot lives, down to the file and line. Generated from the
code by `backend/scripts/code_map.py`; regenerate it after changing code
(`cd backend && uv run python -m scripts.code_map`). Links open the file at the line.

## Contents

1. [What each folder holds](#1-what-each-folder-holds)
2. [Feature index](#2-feature-index)
3. [API endpoints](#3-api-endpoints)
4. [Website pages](#4-website-pages)
5. [Every source file](#5-every-source-file)

## 1. What each folder holds

| Folder or file | What it holds |
|---|---|
| `backend/` | The Python server: API, background worker, AI pipelines, database. |
| `backend/src/finbot/main.py` | Composition root: builds every service and the FastAPI app. |
| `backend/src/finbot/config.py` | All settings, read from environment variables (`.env`). |
| `backend/src/finbot/api/` | HTTP layer: routers (endpoints), request/response schemas, dependencies (sign-in, rate limits), error responses. |
| `backend/src/finbot/application/` | Use cases: one service per job the user can do (register, ask a question, upload a document, reconcile...). |
| `backend/src/finbot/domain/` | Business rules with no I/O: models, enums, password and name policies, document kinds, tax years. |
| `backend/src/finbot/interfaces/` | Ports: the abstract interfaces the application depends on (repositories, LLM, OCR, queue, ...). |
| `backend/src/finbot/infrastructure/` | Adapters that implement the ports: PostgreSQL, Qdrant, Neo4j, Redis, Anthropic, email, encryption, storage. |
| `backend/src/finbot/orchestration/` | LangGraph pipelines and their runners: document ingestion, question answering, reconciliation, knowledge-base publishing. |
| `backend/src/finbot/services/` | The AI and analysis building blocks the pipelines use: OCR and extraction, retrieval, reasoning and tax rules, verification, matching. |
| `backend/src/finbot/jobs/` | The ARQ background worker and its tasks. |
| `backend/src/finbot/security/` | Password hashing and screening, tokens, reCAPTCHA. |
| `backend/alembic/versions/` | Database migrations, in order. |
| `backend/corpus/` | The curated, verified law: Income Tax Ordinance provisions by year. |
| `backend/scripts/` | One-off and maintenance scripts: evaluations, fixtures, seeding, admin creation, this code map. |
| `backend/training/` | Fine-tuning code for BGE-M3 (retrieval) and GLiNER (PII). |
| `backend/tests/` | unit/ (fast, fakes), integration/ (real databases), contract/, fixtures/ (demo files, recorded LLM replies), fakes/. |
| `frontend/` | The React website (Vite, TypeScript, Tailwind). |
| `frontend/src/routes/` | Page frames and the router: landing, chat shell, admin layout, sign-in guards, legal pages. |
| `frontend/src/features/` | One folder per feature (admin, auth, documents, profile, reconciliation, tax): its API calls, pages and components. |
| `frontend/src/shared/` | Used everywhere: components (logo, buttons, loading), API client, session, password meter, field rules, error messages. |
| `frontend/tests/e2e/` | Playwright end-to-end journeys and the QA sweep. |
| `frontend/public/` | Static files served as-is (favicon). |
| `deploy/` | Production: Caddy (HTTPS, security headers), backups, monitoring. |
| `docs/` | Decisions log, deployment and operations guides, evaluations, credit usage, this code map. |
| `demo/` | Synthetic files to attach during a demo, with a suggested flow. |
| `docker-compose.yml` | Local databases and tools (PostgreSQL, Redis, Qdrant, Neo4j, MailHog, Adminer). |
| `docker-compose.prod.yml` | The production stack. |
| `CHANGELOG.md` | Every user-visible change, newest first. |

**How a request flows through the backend:** `api/routers` (HTTP) -> `application`
(the use case) -> `domain` (rules) and `interfaces` (ports) -> `infrastructure`
(databases, AI providers). Slow work is queued to `jobs/worker.py`, which runs the
`orchestration` graphs built from `services`.

## 2. Feature index


### Accounts

| Feature | Where |
|---|---|
| Sign-up endpoint | [backend/src/finbot/api/routers/auth_router.py:52](../backend/src/finbot/api/routers/auth_router.py#L52) |
| Sign-up logic | [backend/src/finbot/application/registration_service.py:70](../backend/src/finbot/application/registration_service.py#L70) |
| Sign-in endpoint | [backend/src/finbot/api/routers/auth_router.py:99](../backend/src/finbot/api/routers/auth_router.py#L99) |
| Sign-in logic and lockout | [backend/src/finbot/application/authentication_service.py:53](../backend/src/finbot/application/authentication_service.py#L53) |
| reCAPTCHA check (server) | [backend/src/finbot/security/recaptcha.py:25](../backend/src/finbot/security/recaptcha.py#L25) |
| reCAPTCHA box (browser) | [frontend/src/shared/components/HumanCheck.tsx:64](../frontend/src/shared/components/HumanCheck.tsx#L64) |
| Password rules | [backend/src/finbot/domain/password_policy.py:62](../backend/src/finbot/domain/password_policy.py#L62) |
| Password guessability + breach check | [backend/src/finbot/security/password_screen.py:44](../backend/src/finbot/security/password_screen.py#L44) |
| Password strength meter (browser) | [frontend/src/shared/password/PasswordStrength.tsx:96](../frontend/src/shared/password/PasswordStrength.tsx#L96) |
| Full-name rules | [backend/src/finbot/domain/name_policy.py:47](../backend/src/finbot/domain/name_policy.py#L47) |
| Full-name rules (browser) | [frontend/src/shared/lib/fieldSchemas.ts:23](../frontend/src/shared/lib/fieldSchemas.ts#L23) |
| Email confirmation | [backend/src/finbot/application/registration_service.py:96](../backend/src/finbot/application/registration_service.py#L96) |
| Password reset | [backend/src/finbot/application/password_reset_service.py:26](../backend/src/finbot/application/password_reset_service.py#L26) |
| Profile changes | [backend/src/finbot/application/profile_service.py:77](../backend/src/finbot/application/profile_service.py#L77) |
| Consent give / withdraw | [backend/src/finbot/application/consent_service.py:47](../backend/src/finbot/application/consent_service.py#L47) |
| Sign-in page | [frontend/src/features/auth/pages/LoginPage.tsx:39](../frontend/src/features/auth/pages/LoginPage.tsx#L39) |
| Sign-up page | [frontend/src/features/auth/pages/RegisterPage.tsx:38](../frontend/src/features/auth/pages/RegisterPage.tsx#L38) |
| Profile page | [frontend/src/features/profile/pages/ProfilePage.tsx:202](../frontend/src/features/profile/pages/ProfilePage.tsx#L202) |

### Chat

| Feature | Where |
|---|---|
| Chat page (messages, send, attachments) | [frontend/src/features/tax/chat/ChatPage.tsx:121](../frontend/src/features/tax/chat/ChatPage.tsx#L121) |
| Message box (composer) | [frontend/src/features/tax/chat/Composer.tsx:84](../frontend/src/features/tax/chat/Composer.tsx#L84) |
| Attachment cards in the composer | [frontend/src/features/tax/chat/Attachments.tsx:46](../frontend/src/features/tax/chat/Attachments.tsx#L46) |
| Item menu: remove / delete | [frontend/src/features/tax/chat/ItemActions.tsx:13](../frontend/src/features/tax/chat/ItemActions.tsx#L13) |
| + menu (upload choices) | [frontend/src/routes/ChatRoute.tsx:72](../frontend/src/routes/ChatRoute.tsx#L72) |
| Sidebar: chat list, rename, pin, delete | [frontend/src/features/tax/chat/ConversationList.tsx:216](../frontend/src/features/tax/chat/ConversationList.tsx#L216) |
| Answer bubble and citations | [frontend/src/features/tax/chat/ChatMessages.tsx:328](../frontend/src/features/tax/chat/ChatMessages.tsx#L328) |
| Chats (start, rename, link, unlink) | [backend/src/finbot/application/conversation_service.py:46](../backend/src/finbot/application/conversation_service.py#L46) |

### Questions

| Feature | Where |
|---|---|
| Ask a question (queue it) | [backend/src/finbot/application/tax_question_service.py:74](../backend/src/finbot/application/tax_question_service.py#L74) |
| Question pipeline (graph) | [backend/src/finbot/orchestration/reasoning_graph.py:67](../backend/src/finbot/orchestration/reasoning_graph.py#L67) |
| Hello / small-talk replies | [backend/src/finbot/services/reasoning/general_replier.py:49](../backend/src/finbot/services/reasoning/general_replier.py#L49) |
| Urdu / Roman Urdu translation | [backend/src/finbot/services/reasoning/question_translator.py:31](../backend/src/finbot/services/reasoning/question_translator.py#L31) |
| Law retrieval (Qdrant + Neo4j) | [backend/src/finbot/services/retrieval/retriever.py:108](../backend/src/finbot/services/retrieval/retriever.py#L108) |
| Answer drafting (Claude) | [backend/src/finbot/services/reasoning/explanation_drafter.py:122](../backend/src/finbot/services/reasoning/explanation_drafter.py#L122) |
| Fact-checking each claim | [backend/src/finbot/services/verification/verification_service.py:89](../backend/src/finbot/services/verification/verification_service.py#L89) |
| Claude API client | [backend/src/finbot/infrastructure/llm/anthropic_llm_service.py:43](../backend/src/finbot/infrastructure/llm/anthropic_llm_service.py#L43) |
| Spending budget for Claude | [backend/src/finbot/infrastructure/llm/budgeted_llm_service.py:34](../backend/src/finbot/infrastructure/llm/budgeted_llm_service.py#L34) |

### Calculation

| Feature | Where |
|---|---|
| Request a calculation | [backend/src/finbot/application/tax_calculation_service.py:125](../backend/src/finbot/application/tax_calculation_service.py#L125) |
| Tax rules by year (registry) | [backend/src/finbot/services/reasoning/rule_registry.py:61](../backend/src/finbot/services/reasoning/rule_registry.py#L61) |
| Salary tax rule, TY2026 | [backend/src/finbot/services/reasoning/rules/salary_tax_ty2026_v1.py:22](../backend/src/finbot/services/reasoning/rules/salary_tax_ty2026_v1.py#L22) |
| Calculation card in chat | [frontend/src/features/tax/chat/CalculationCard.tsx:14](../frontend/src/features/tax/chat/CalculationCard.tsx#L14) |

### Documents

| Feature | Where |
|---|---|
| Upload endpoint | [backend/src/finbot/api/routers/document_router.py:73](../backend/src/finbot/api/routers/document_router.py#L73) |
| Upload checks and encrypted storage | [backend/src/finbot/application/document_service.py:68](../backend/src/finbot/application/document_service.py#L68) |
| Ingestion pipeline (graph) | [backend/src/finbot/orchestration/ingestion_graph.py:57](../backend/src/finbot/orchestration/ingestion_graph.py#L57) |
| OCR | [backend/src/finbot/services/document_intelligence/ocr_engine.py:59](../backend/src/finbot/services/document_intelligence/ocr_engine.py#L59) |
| Masking ID numbers and names | [backend/src/finbot/services/document_intelligence/pii_masker.py:72](../backend/src/finbot/services/document_intelligence/pii_masker.py#L72) |
| Field extraction | [backend/src/finbot/services/document_intelligence/field_extractor.py:108](../backend/src/finbot/services/document_intelligence/field_extractor.py#L108) |
| Document kinds and their fields | [backend/src/finbot/domain/document_kinds.py:127](../backend/src/finbot/domain/document_kinds.py#L127) |
| Review and confirm values | [backend/src/finbot/application/document_review_service.py:60](../backend/src/finbot/application/document_review_service.py#L60) |
| Document review page | [frontend/src/features/documents/pages/DocumentReviewPage.tsx:29](../frontend/src/features/documents/pages/DocumentReviewPage.tsx#L29) |

### Reconciliation

| Feature | Where |
|---|---|
| Bank-record import | [backend/src/finbot/application/transaction_import_service.py:77](../backend/src/finbot/application/transaction_import_service.py#L77) |
| Column mapping | [backend/src/finbot/services/reconciliation/column_mapper.py:53](../backend/src/finbot/services/reconciliation/column_mapper.py#L53) |
| Run a reconciliation | [backend/src/finbot/application/reconciliation_service.py:44](../backend/src/finbot/application/reconciliation_service.py#L44) |
| Reconciliation pipeline (graph) | [backend/src/finbot/orchestration/reconciliation_graph.py:32](../backend/src/finbot/orchestration/reconciliation_graph.py#L32) |
| Fuzzy name matching | [backend/src/finbot/services/reconciliation/fuzzy_matcher.py:17](../backend/src/finbot/services/reconciliation/fuzzy_matcher.py#L17) |
| Finding classes (missing, duplicate...) | [backend/src/finbot/services/reconciliation/discrepancy_classifier.py:34](../backend/src/finbot/services/reconciliation/discrepancy_classifier.py#L34) |
| Accept / resolve / escalate a finding | [backend/src/finbot/application/finding_service.py:53](../backend/src/finbot/application/finding_service.py#L53) |

### Admin

| Feature | Where |
|---|---|
| Admin service (all controls) | [backend/src/finbot/application/admin_service.py:86](../backend/src/finbot/application/admin_service.py#L86) |
| Admin endpoints | [backend/src/finbot/api/routers/admin_router.py:32](../backend/src/finbot/api/routers/admin_router.py#L32) |
| Counts, user list, filters (SQL) | [backend/src/finbot/infrastructure/database/admin_queries.py:50](../backend/src/finbot/infrastructure/database/admin_queries.py#L50) |
| Overview tile detail pages (SQL) | [backend/src/finbot/infrastructure/database/admin_insights.py:43](../backend/src/finbot/infrastructure/database/admin_insights.py#L43) |
| Dashboard pages (all sections) | [frontend/src/features/admin/pages/AdminSections.tsx:278](../frontend/src/features/admin/pages/AdminSections.tsx#L278) |
| Users page with filters | [frontend/src/features/admin/pages/AdminSections.tsx:498](../frontend/src/features/admin/pages/AdminSections.tsx#L498) |
| Tile detail page | [frontend/src/features/admin/pages/AdminSections.tsx:920](../frontend/src/features/admin/pages/AdminSections.tsx#L920) |
| Admin frame and sidebar | [frontend/src/routes/AdminLayout.tsx:78](../frontend/src/routes/AdminLayout.tsx#L78) |
| Create the admin account | [backend/scripts/create_admin.py:74](../backend/scripts/create_admin.py#L74) |

### Website

| Feature | Where |
|---|---|
| All routes (URL -> page) | [frontend/src/routes/router.tsx:45](../frontend/src/routes/router.tsx#L45) |
| Landing page | [frontend/src/routes/LandingPage.tsx:326](../frontend/src/routes/LandingPage.tsx#L326) |
| Landing hero: FinBot name and orbit | [frontend/src/routes/LandingPage.tsx:389](../frontend/src/routes/LandingPage.tsx#L389) |
| Scroll-reveal animations | [frontend/src/routes/LandingPage.tsx:228](../frontend/src/routes/LandingPage.tsx#L228) |
| Logo (Fb monogram) | [frontend/src/shared/components/Logo.tsx:25](../frontend/src/shared/components/Logo.tsx#L25) |
| Back button | [frontend/src/shared/components/BackButton.tsx:9](../frontend/src/shared/components/BackButton.tsx#L9) |
| Loading screens | [frontend/src/shared/components/Loading.tsx:10](../frontend/src/shared/components/Loading.tsx#L10) |
| Theme colours and animations (CSS) | [frontend/src/index.css:14](../frontend/src/index.css#L14) |
| Error messages shown to users | [frontend/src/shared/lib/problemMessages.ts:31](../frontend/src/shared/lib/problemMessages.ts#L31) |
| Privacy policy and terms | [frontend/src/routes/LegalPage.tsx:192](../frontend/src/routes/LegalPage.tsx#L192) |

### Platform

| Feature | Where |
|---|---|
| App assembly (every service wired) | [backend/src/finbot/main.py:337](../backend/src/finbot/main.py#L337) |
| Settings (.env) | [backend/src/finbot/config.py:71](../backend/src/finbot/config.py#L71) |
| Background worker | [backend/src/finbot/jobs/worker.py:161](../backend/src/finbot/jobs/worker.py#L161) |
| Rate limits | [backend/src/finbot/api/dependencies.py:124](../backend/src/finbot/api/dependencies.py#L124) |
| Error responses (problem+json) | [backend/src/finbot/api/errors.py:71](../backend/src/finbot/api/errors.py#L71) |
| Health checks | [backend/src/finbot/api/routers/health_router.py:22](../backend/src/finbot/api/routers/health_router.py#L22) |

## 3. API endpoints

| Method | Path | Handler |
|---|---|---|
| GET | `/api/v1/admin/overview` | [backend/src/finbot/api/routers/admin_router.py:50](../backend/src/finbot/api/routers/admin_router.py#L50) `overview` |
| GET | `/api/v1/admin/insights/{area}` | [backend/src/finbot/api/routers/admin_router.py:56](../backend/src/finbot/api/routers/admin_router.py#L56) `insight` |
| GET | `/api/v1/admin/users` | [backend/src/finbot/api/routers/admin_router.py:66](../backend/src/finbot/api/routers/admin_router.py#L66) `users` |
| POST | `/api/v1/admin/users/{user_id}/suspend` | [backend/src/finbot/api/routers/admin_router.py:86](../backend/src/finbot/api/routers/admin_router.py#L86) `suspend` |
| POST | `/api/v1/admin/users/{user_id}/reinstate` | [backend/src/finbot/api/routers/admin_router.py:92](../backend/src/finbot/api/routers/admin_router.py#L92) `reinstate` |
| POST | `/api/v1/admin/users/{user_id}/unlock` | [backend/src/finbot/api/routers/admin_router.py:98](../backend/src/finbot/api/routers/admin_router.py#L98) `unlock` |
| POST | `/api/v1/admin/users/{user_id}/sign-out` | [backend/src/finbot/api/routers/admin_router.py:104](../backend/src/finbot/api/routers/admin_router.py#L104) `sign_out` |
| PUT | `/api/v1/admin/users/{user_id}/role` | [backend/src/finbot/api/routers/admin_router.py:110](../backend/src/finbot/api/routers/admin_router.py#L110) `set_role` |
| GET | `/api/v1/admin/audit` | [backend/src/finbot/api/routers/admin_router.py:118](../backend/src/finbot/api/routers/admin_router.py#L118) `audit` |
| GET | `/api/v1/admin/escalations` | [backend/src/finbot/api/routers/admin_router.py:131](../backend/src/finbot/api/routers/admin_router.py#L131) `escalations` |
| POST | `/api/v1/auth/registrations` | [backend/src/finbot/api/routers/auth_router.py:52](../backend/src/finbot/api/routers/auth_router.py#L52) `register` |
| POST | `/api/v1/auth/email-verifications` | [backend/src/finbot/api/routers/auth_router.py:74](../backend/src/finbot/api/routers/auth_router.py#L74) `verify_email` |
| POST | `/api/v1/auth/verification-emails` | [backend/src/finbot/api/routers/auth_router.py:87](../backend/src/finbot/api/routers/auth_router.py#L87) `resend_verification_email` |
| POST | `/api/v1/auth/sessions` | [backend/src/finbot/api/routers/auth_router.py:99](../backend/src/finbot/api/routers/auth_router.py#L99) `log_in` |
| POST | `/api/v1/auth/tokens` | [backend/src/finbot/api/routers/auth_router.py:110](../backend/src/finbot/api/routers/auth_router.py#L110) `refresh_session` |
| DELETE | `/api/v1/auth/sessions/current` | [backend/src/finbot/api/routers/auth_router.py:127](../backend/src/finbot/api/routers/auth_router.py#L127) `log_out` |
| POST | `/api/v1/auth/password-resets` | [backend/src/finbot/api/routers/auth_router.py:142](../backend/src/finbot/api/routers/auth_router.py#L142) `request_password_reset` |
| POST | `/api/v1/auth/password-resets/confirmation` | [backend/src/finbot/api/routers/auth_router.py:155](../backend/src/finbot/api/routers/auth_router.py#L155) `confirm_password_reset` |
| POST | `/api/v1/documents` | [backend/src/finbot/api/routers/document_router.py:73](../backend/src/finbot/api/routers/document_router.py#L73) `upload_document` |
| GET | `/api/v1/documents` | [backend/src/finbot/api/routers/document_router.py:93](../backend/src/finbot/api/routers/document_router.py#L93) `list_documents` |
| GET | `/api/v1/documents/{document_id}` | [backend/src/finbot/api/routers/document_router.py:99](../backend/src/finbot/api/routers/document_router.py#L99) `get_document` |
| GET | `/api/v1/documents/{document_id}/pages/{page}` | [backend/src/finbot/api/routers/document_router.py:117](../backend/src/finbot/api/routers/document_router.py#L117) `get_page_image` |
| POST | `/api/v1/documents/{document_id}/field-checks` | [backend/src/finbot/api/routers/document_router.py:132](../backend/src/finbot/api/routers/document_router.py#L132) `check_field` |
| POST | `/api/v1/documents/{document_id}/confirmation` | [backend/src/finbot/api/routers/document_router.py:148](../backend/src/finbot/api/routers/document_router.py#L148) `confirm_document` |
| DELETE | `/api/v1/documents/{document_id}` | [backend/src/finbot/api/routers/document_router.py:162](../backend/src/finbot/api/routers/document_router.py#L162) `discard_document` |
| GET | `/api/v1/health/live` | [backend/src/finbot/api/routers/health_router.py:55](../backend/src/finbot/api/routers/health_router.py#L55) `read_liveness` |
| GET | `/api/v1/health/ready` | [backend/src/finbot/api/routers/health_router.py:65](../backend/src/finbot/api/routers/health_router.py#L65) `read_readiness` |
| GET | `/api/v1/profile` | [backend/src/finbot/api/routers/profile_router.py:48](../backend/src/finbot/api/routers/profile_router.py#L48) `read_profile` |
| PATCH | `/api/v1/profile` | [backend/src/finbot/api/routers/profile_router.py:54](../backend/src/finbot/api/routers/profile_router.py#L54) `update_profile` |
| PUT | `/api/v1/profile/password` | [backend/src/finbot/api/routers/profile_router.py:70](../backend/src/finbot/api/routers/profile_router.py#L70) `change_password` |
| GET | `/api/v1/profile/consent/withdrawal-impact` | [backend/src/finbot/api/routers/profile_router.py:82](../backend/src/finbot/api/routers/profile_router.py#L82) `read_withdrawal_impact` |
| POST | `/api/v1/profile/consent-grants` | [backend/src/finbot/api/routers/profile_router.py:90](../backend/src/finbot/api/routers/profile_router.py#L90) `grant_consent` |
| POST | `/api/v1/profile/consent-withdrawals` | [backend/src/finbot/api/routers/profile_router.py:99](../backend/src/finbot/api/routers/profile_router.py#L99) `withdraw_consent` |
| GET | `/api/v1/profile/sessions` | [backend/src/finbot/api/routers/profile_router.py:110](../backend/src/finbot/api/routers/profile_router.py#L110) `read_sessions` |
| POST | `/api/v1/profile/sessions/sign-out-others` | [backend/src/finbot/api/routers/profile_router.py:116](../backend/src/finbot/api/routers/profile_router.py#L116) `sign_out_other_devices` |
| GET | `/api/v1/profile/export` | [backend/src/finbot/api/routers/profile_router.py:126](../backend/src/finbot/api/routers/profile_router.py#L126) `export_data` |
| POST | `/api/v1/profile/closure` | [backend/src/finbot/api/routers/profile_router.py:169](../backend/src/finbot/api/routers/profile_router.py#L169) `close_account` |
| POST | `/api/v1/reconciliation-runs` | [backend/src/finbot/api/routers/reconciliation_router.py:51](../backend/src/finbot/api/routers/reconciliation_router.py#L51) `request_run` |
| GET | `/api/v1/reconciliation-runs` | [backend/src/finbot/api/routers/reconciliation_router.py:60](../backend/src/finbot/api/routers/reconciliation_router.py#L60) `list_runs` |
| GET | `/api/v1/reconciliation-runs/{run_id}` | [backend/src/finbot/api/routers/reconciliation_router.py:69](../backend/src/finbot/api/routers/reconciliation_router.py#L69) `get_report` |
| POST | `/api/v1/reconciliation-runs/{run_id}/reruns` | [backend/src/finbot/api/routers/reconciliation_router.py:83](../backend/src/finbot/api/routers/reconciliation_router.py#L83) `rerun` |
| GET | `/api/v1/findings/{finding_id}` | [backend/src/finbot/api/routers/reconciliation_router.py:94](../backend/src/finbot/api/routers/reconciliation_router.py#L94) `get_finding` |
| POST | `/api/v1/findings/{finding_id}/acceptance` | [backend/src/finbot/api/routers/reconciliation_router.py:107](../backend/src/finbot/api/routers/reconciliation_router.py#L107) `accept_finding` |
| POST | `/api/v1/findings/{finding_id}/escalation` | [backend/src/finbot/api/routers/reconciliation_router.py:118](../backend/src/finbot/api/routers/reconciliation_router.py#L118) `escalate_finding` |
| POST | `/api/v1/findings/{finding_id}/resolution` | [backend/src/finbot/api/routers/reconciliation_router.py:131](../backend/src/finbot/api/routers/reconciliation_router.py#L131) `resolve_finding` |
| POST | `/api/v1/conversations` | [backend/src/finbot/api/routers/tax_router.py:53](../backend/src/finbot/api/routers/tax_router.py#L53) `start_conversation` |
| GET | `/api/v1/conversations` | [backend/src/finbot/api/routers/tax_router.py:59](../backend/src/finbot/api/routers/tax_router.py#L59) `list_conversations` |
| PATCH | `/api/v1/conversations/{conversation_id}` | [backend/src/finbot/api/routers/tax_router.py:71](../backend/src/finbot/api/routers/tax_router.py#L71) `rename_conversation` |
| DELETE | `/api/v1/conversations/{conversation_id}` | [backend/src/finbot/api/routers/tax_router.py:88](../backend/src/finbot/api/routers/tax_router.py#L88) `delete_conversation` |
| GET | `/api/v1/conversations/{conversation_id}/items` | [backend/src/finbot/api/routers/tax_router.py:100](../backend/src/finbot/api/routers/tax_router.py#L100) `list_conversation_items` |
| POST | `/api/v1/conversations/{conversation_id}/items` | [backend/src/finbot/api/routers/tax_router.py:113](../backend/src/finbot/api/routers/tax_router.py#L113) `link_conversation_item` |
| DELETE | `/api/v1/conversations/{conversation_id}/items/{item_id}` | [backend/src/finbot/api/routers/tax_router.py:132](../backend/src/finbot/api/routers/tax_router.py#L132) `unlink_conversation_item` |
| POST | `/api/v1/tax-questions` | [backend/src/finbot/api/routers/tax_router.py:149](../backend/src/finbot/api/routers/tax_router.py#L149) `ask_question` |
| GET | `/api/v1/tax-questions` | [backend/src/finbot/api/routers/tax_router.py:158](../backend/src/finbot/api/routers/tax_router.py#L158) `list_questions` |
| GET | `/api/v1/tax-questions/{query_id}` | [backend/src/finbot/api/routers/tax_router.py:167](../backend/src/finbot/api/routers/tax_router.py#L167) `get_question` |
| GET | `/api/v1/tax-conversations/{conversation_id}` | [backend/src/finbot/api/routers/tax_router.py:176](../backend/src/finbot/api/routers/tax_router.py#L176) `get_conversation` |
| GET | `/api/v1/tax-calculation-types` | [backend/src/finbot/api/routers/tax_router.py:188](../backend/src/finbot/api/routers/tax_router.py#L188) `list_calculation_types` |
| POST | `/api/v1/tax-calculations` | [backend/src/finbot/api/routers/tax_router.py:203](../backend/src/finbot/api/routers/tax_router.py#L203) `request_calculation` |
| GET | `/api/v1/tax-calculations` | [backend/src/finbot/api/routers/tax_router.py:213](../backend/src/finbot/api/routers/tax_router.py#L213) `list_calculations` |
| GET | `/api/v1/tax-calculations/{calculation_id}` | [backend/src/finbot/api/routers/tax_router.py:224](../backend/src/finbot/api/routers/tax_router.py#L224) `get_calculation` |
| POST | `/api/v1/transaction-imports` | [backend/src/finbot/api/routers/transaction_router.py:63](../backend/src/finbot/api/routers/transaction_router.py#L63) `upload_records` |
| POST | `/api/v1/transaction-imports/from-document/{document_id}` | [backend/src/finbot/api/routers/transaction_router.py:83](../backend/src/finbot/api/routers/transaction_router.py#L83) `import_statement` |
| GET | `/api/v1/transaction-imports` | [backend/src/finbot/api/routers/transaction_router.py:95](../backend/src/finbot/api/routers/transaction_router.py#L95) `list_imports` |
| GET | `/api/v1/transaction-imports/{import_id}` | [backend/src/finbot/api/routers/transaction_router.py:101](../backend/src/finbot/api/routers/transaction_router.py#L101) `get_import` |
| GET | `/api/v1/transaction-imports/{import_id}/preview` | [backend/src/finbot/api/routers/transaction_router.py:112](../backend/src/finbot/api/routers/transaction_router.py#L112) `get_preview` |
| PUT | `/api/v1/transaction-imports/{import_id}/mapping` | [backend/src/finbot/api/routers/transaction_router.py:126](../backend/src/finbot/api/routers/transaction_router.py#L126) `confirm_mapping` |
| GET | `/api/v1/transaction-imports/{import_id}/rejected-rows` | [backend/src/finbot/api/routers/transaction_router.py:142](../backend/src/finbot/api/routers/transaction_router.py#L142) `download_rejected_rows` |

## 4. Website pages

| URL | Defined at | Page |
|---|---|---|
| `/` | [frontend/src/routes/router.tsx:52](../frontend/src/routes/router.tsx#L52) | HomeRoute |
| `/register` | [frontend/src/routes/router.tsx:53](../frontend/src/routes/router.tsx#L53) | RegisterPage |
| `/login` | [frontend/src/routes/router.tsx:54](../frontend/src/routes/router.tsx#L54) | LoginPage |
| `/verify-email` | [frontend/src/routes/router.tsx:56](../frontend/src/routes/router.tsx#L56) | VerifyEmailPage |
| `/forgot-password` | [frontend/src/routes/router.tsx:61](../frontend/src/routes/router.tsx#L61) | ForgotPasswordPage |
| `/reset-password` | [frontend/src/routes/router.tsx:66](../frontend/src/routes/router.tsx#L66) | ResetPasswordPage |
| `/status` | [frontend/src/routes/router.tsx:70](../frontend/src/routes/router.tsx#L70) | StatusPage |
| `/privacy` | [frontend/src/routes/router.tsx:71](../frontend/src/routes/router.tsx#L71) | PrivacyPage |
| `/terms` | [frontend/src/routes/router.tsx:72](../frontend/src/routes/router.tsx#L72) | TermsPage |
| `/admin` | [frontend/src/routes/router.tsx:81](../frontend/src/routes/router.tsx#L81) | AdminLayout |
| `/admin/accounts` | [frontend/src/routes/router.tsx:86](../frontend/src/routes/router.tsx#L86) | AccountsInsight |
| `/admin/questions` | [frontend/src/routes/router.tsx:91](../frontend/src/routes/router.tsx#L91) | QuestionsInsight |
| `/admin/documents` | [frontend/src/routes/router.tsx:96](../frontend/src/routes/router.tsx#L96) | DocumentsInsight |
| `/admin/reconciliations` | [frontend/src/routes/router.tsx:101](../frontend/src/routes/router.tsx#L101) | ReconciliationsInsight |
| `/admin/users` | [frontend/src/routes/router.tsx:105](../frontend/src/routes/router.tsx#L105) | UsersSection |
| `/admin/escalations` | [frontend/src/routes/router.tsx:107](../frontend/src/routes/router.tsx#L107) | EscalationsSection |
| `/admin/activity` | [frontend/src/routes/router.tsx:112](../frontend/src/routes/router.tsx#L112) | ActivitySection |
| `/admin/law` | [frontend/src/routes/router.tsx:116](../frontend/src/routes/router.tsx#L116) | LawSection |
| `/admin/spend` | [frontend/src/routes/router.tsx:118](../frontend/src/routes/router.tsx#L118) | SpendSection |
| `/c/:conversationId` | [frontend/src/routes/router.tsx:134](../frontend/src/routes/router.tsx#L134) | ChatRoute |
| `/profile` | [frontend/src/routes/router.tsx:139](../frontend/src/routes/router.tsx#L139) | ProfilePage |
| `/documents` | [frontend/src/routes/router.tsx:147](../frontend/src/routes/router.tsx#L147) | DocumentsPage |
| `/documents/:documentId` | [frontend/src/routes/router.tsx:155](../frontend/src/routes/router.tsx#L155) | DocumentReviewPage |
| `/transactions` | [frontend/src/routes/router.tsx:163](../frontend/src/routes/router.tsx#L163) | ImportsPage |
| `/transactions/:importId` | [frontend/src/routes/router.tsx:171](../frontend/src/routes/router.tsx#L171) | ImportPage |
| `/reconciliation` | [frontend/src/routes/router.tsx:179](../frontend/src/routes/router.tsx#L179) | ReconciliationPage |
| `/reconciliation/:runId` | [frontend/src/routes/router.tsx:187](../frontend/src/routes/router.tsx#L187) | RunReportPage |
| `/findings/:findingId` | [frontend/src/routes/router.tsx:195](../frontend/src/routes/router.tsx#L195) | FindingPage |
| `/ask` | [frontend/src/routes/router.tsx:203](../frontend/src/routes/router.tsx#L203) | AskPage |
| `/calculate` | [frontend/src/routes/router.tsx:208](../frontend/src/routes/router.tsx#L208) | CalculatePage |
| `/calculations/:calculationId` | [frontend/src/routes/router.tsx:216](../frontend/src/routes/router.tsx#L216) | CalculationPage |
| `(any other address)` | [frontend/src/routes/router.tsx:229](../frontend/src/routes/router.tsx#L229) | NotFoundPage |

## 5. Every source file

Each file with its first line of documentation and its top-level classes,
functions and exports (`name:line`). Tests are left out.

### Backend

#### `backend/src/finbot/api/`

- **[account_services.py](../backend/src/finbot/api/account_services.py)** - Everything the account routers need, built once by the composition root.  
  `RateLimit`:22, `RefreshCookiePolicy`:30, `AccountServices`:38
- **[admin_services.py](../backend/src/finbot/api/admin_services.py)** - What the admin router needs, built once by the composition root.  
  `AdminServices`:11
- **[correlation_middleware.py](../backend/src/finbot/api/correlation_middleware.py)** - Generates the correlation id at the gateway and threads it through the request.  
  `resolve_correlation_id`:35, `CorrelationIdMiddleware`:42, `route_template`:90
- **[dependencies.py](../backend/src/finbot/api/dependencies.py)** - FastAPI dependencies that hand routers what the composition root built.  
  `get_health_probes`:41, `get_account_services`:47, `get_document_services`:56, `get_reconciliation_services`:65, `get_tax_services`:74, `get_admin_services`:83, `get_current_user`:92, `get_verified_user`:114, `rate_limited`:124, `upload_rate_limited`:133, `import_rate_limited`:138, `question_rate_limited`:143
- **[document_services.py](../backend/src/finbot/api/document_services.py)** - Everything the document router needs, built once by the composition root.  
  `DocumentServices`:15
- **[errors.py](../backend/src/finbot/api/errors.py)** - Maps every failure to an RFC 7807 problem+json response with a stable code.  
  `FieldError`:50, `ProblemDetail`:60, `problem_responses`:71, `use_problem_media_type`:83, `build_problem_response`:100, `register_exception_handlers`:215, `UnhandledErrorMiddleware`:228
- **[reconciliation_services.py](../backend/src/finbot/api/reconciliation_services.py)** - What the M3 routers need (UC-07 to UC-09), built once by the composition root.  
  `ReconciliationServices`:17
- **[request_body.py](../backend/src/finbot/api/request_body.py)** - Reading an uploaded file from the raw request body, refusing it once it is too large.  
  `read_limited`:16

#### `backend/src/finbot/api/routers/`

- **[admin_router.py](../backend/src/finbot/api/routers/admin_router.py)** - The admin dashboard's API: Platform Admins only.  
  `overview`:50, `insight`:56, `users`:66, `suspend`:86, `reinstate`:92, `unlock`:98, `sign_out`:104, `set_role`:110, `audit`:118, `escalations`:131
- **[auth_router.py](../backend/src/finbot/api/routers/auth_router.py)** - UC-01 Register Account and UC-02 Log In.  
  `register`:52, `verify_email`:74, `resend_verification_email`:87, `log_in`:99, `refresh_session`:110, `log_out`:127, `request_password_reset`:142, `confirm_password_reset`:155
- **[document_router.py](../backend/src/finbot/api/routers/document_router.py)** - UC-04 Upload Financial Document and UC-06 Review Extracted Fields.  
  `upload_document`:73, `list_documents`:93, `get_document`:99, `get_page_image`:117, `check_field`:132, `confirm_document`:148, `discard_document`:162
- **[health_router.py](../backend/src/finbot/api/routers/health_router.py)** - Liveness and readiness endpoints.  
  `ReadinessStatus`:25, `LivenessResponse`:32, `DependencyHealthResponse`:38, `ReadinessResponse`:47, `read_liveness`:55, `read_readiness`:65
- **[profile_router.py](../backend/src/finbot/api/routers/profile_router.py)** - UC-03 Manage Profile and Consent: the signed-in user's own account only.  
  `read_profile`:48, `update_profile`:54, `change_password`:70, `read_withdrawal_impact`:82, `grant_consent`:90, `withdraw_consent`:99, `read_sessions`:110, `sign_out_other_devices`:116, `export_data`:126, `close_account`:169
- **[reconciliation_router.py](../backend/src/finbot/api/routers/reconciliation_router.py)** - UC-08 Run Reconciliation and UC-09 View & Resolve Discrepancies.  
  `request_run`:51, `list_runs`:60, `get_report`:69, `rerun`:83, `get_finding`:94, `accept_finding`:107, `escalate_finding`:118, `resolve_finding`:131
- **[tax_router.py](../backend/src/finbot/api/routers/tax_router.py)** - UC-10 Ask Tax Question and UC-11 Calculate Tax, and the chat's conversations.  
  `start_conversation`:53, `list_conversations`:59, `rename_conversation`:71, `delete_conversation`:88, `list_conversation_items`:100, `link_conversation_item`:113, `unlink_conversation_item`:132, `ask_question`:149, `list_questions`:158, `get_question`:167, `get_conversation`:176, `list_calculation_types`:188 (+3 more)
- **[transaction_router.py](../backend/src/finbot/api/routers/transaction_router.py)** - UC-07 Import Transaction Records.  
  `upload_records`:63, `import_statement`:83, `list_imports`:95, `get_import`:101, `get_preview`:112, `confirm_mapping`:126, `download_rejected_rows`:142

#### `backend/src/finbot/api/schemas/`

- **[accounts.py](../backend/src/finbot/api/schemas/accounts.py)** - Request and response bodies for accounts, sessions, profile and consent (UC-01 to UC-03).  
  `RegistrationRequest`:46, `EmailVerificationRequest`:56, `LoginRequest`:62, `PasswordResetRequest`:70, `PasswordResetConfirmation`:76, `ProfileUpdateRequest`:83, `PasswordChangeRequest`:91, `ConsentWithdrawalRequest`:98, `AccountClosureRequest`:104, `ActiveSessionsResponse`:111, `AccountResponse`:117, `SessionResponse`:142 (+1 more)
- **[admin.py](../backend/src/finbot/api/schemas/admin.py)** - Response bodies for the admin dashboard (Platform Admins only).  
  `CountsResponse`:24, `ActivityResponse`:42, `KnowledgeBaseResponse`:63, `RuleResponse`:74, `SpendResponse`:95, `OverviewResponse`:104, `AdminUserResponse`:155, `UserPageResponse`:190, `UserStateResponse`:197, `SignOutResponse`:216, `RoleRequest`:222, `AuditEntryResponse`:230 (+5 more)
- **[documents.py](../backend/src/finbot/api/schemas/documents.py)** - Request and response bodies for documents (UC-04, UC-06).  
  `FieldCheckRequest`:28, `ConfirmationRequest`:35, `IssueResponse`:41, `ShownValueResponse`:53, `SourceRegionResponse`:65, `FieldResponse`:84, `DocumentResponse`:113, `DocumentDetailResponse`:140, `FieldCheckResponse`:154
- **[reconciliation.py](../backend/src/finbot/api/schemas/reconciliation.py)** - Request and response bodies for reconciliation runs and findings (UC-08, UC-09).  
  `ThresholdsBody`:49, `RunRequest`:70, `RerunRequest`:78, `AcceptRequest`:84, `ResolveRequest`:90, `RunResponse`:98, `ComparisonResponse`:139, `FindingResponse`:158, `RecordResponse`:209, `PairedMonthResponse`:234, `RunReportResponse`:259, `CertificateResponse`:278 (+1 more)
- **[tax.py](../backend/src/finbot/api/schemas/tax.py)** - Request and response bodies for tax questions and calculations (UC-10, UC-11).  
  `QuestionRequest`:58, `EvidenceResponse`:68, `CalculationOfferResponse`:91, `QuestionSummaryResponse`:98, `QuestionResponse`:121, `CalculationInputResponse`:176, `CalculationTypeResponse`:186, `CalculationRequest`:217, `CalculationStepResponse`:237, `CalculationSummaryResponse`:244, `CalculationResponse`:269, `ConversationResponse`:309 (+4 more)
- **[transactions.py](../backend/src/finbot/api/schemas/transactions.py)** - Request and response bodies for transaction imports (UC-07).  
  `MappingBody`:29, `RejectedRowResponse`:47, `ImportResponse`:60, `ImportPreviewResponse`:105

#### `backend/src/finbot/api/`

- **[session_cookie.py](../backend/src/finbot/api/session_cookie.py)** - The refresh-token cookie: httpOnly, SameSite=Strict, scoped to the auth routes.  
  `set_refresh_cookie`:18, `clear_refresh_cookie`:31
- **[tax_services.py](../backend/src/finbot/api/tax_services.py)** - What the M5 router needs (UC-10, UC-11), built once by the composition root.  
  `TaxServices`:15

#### `backend/src/finbot/application/`

- **[account_closure_service.py](../backend/src/finbot/application/account_closure_service.py)** - The owner deletes their own account.  
  `AccountClosureService`:36
- **[admin_service.py](../backend/src/finbot/application/admin_service.py)** - The admin dashboard: what a Platform Admin sees and the controls they hold.  
  `RuleStatus`:55, `Spend`:66, `Overview`:76, `AdminService`:86
- **[authentication_service.py](../backend/src/finbot/application/authentication_service.py)** - UC-02 Log In: sign-in, lockout, session refresh and sign-out.  
  `AuthenticationService`:31
- **[consent_service.py](../backend/src/finbot/application/consent_service.py)** - UC-03 A1.3 and A2.3: grant and withdraw consent to process financial documents.  
  `WithdrawalConsequence`:26, `WithdrawalImpact`:40, `ConsentService`:47
- **[conversation_service.py](../backend/src/finbot/application/conversation_service.py)** - Conversations for the chat-first interface: start one, list them, link work to them.  
  `ConversationSummary`:38, `ConversationService`:46
- **[document_consent_participant.py](../backend/src/finbot/application/document_consent_participant.py)** - UC-03 A2.3 for documents: withdrawing consent discards every document.  
  `DocumentConsentParticipant`:25
- **[document_query_service.py](../backend/src/finbot/application/document_query_service.py)** - Simple reads of the user's own documents (brief section 2: no orchestrator).  
  `DocumentQueryService`:22
- **[document_review_service.py](../backend/src/finbot/application/document_review_service.py)** - UC-06 Review Extracted Fields: check corrections, then confirm the record.  
  `CheckedValue`:52, `DocumentReviewService`:60
- **[document_service.py](../backend/src/finbot/application/document_service.py)** - UC-04 steps 1-3 and A3.11: accepting an upload, and discarding a document.  
  `UploadCommand`:59, `DocumentService`:68, `owned_document`:160, `destroy_parts`:170
- **[document_views.py](../backend/src/finbot/application/document_views.py)** - What the owner of a document is shown: plain values, their own names, never identifiers.  
  `ShownValue`:27, `FieldView`:35, `DocumentDetail`:50, `FieldPresenter`:57
- **[email_link_issuer.py](../backend/src/finbot/application/email_link_issuer.py)** - Issuing single-use email links (confirmation and password reset).  
  `EmailTokenLifetimes`:23, `EmailLinkIssuer`:30
- **[email_links.py](../backend/src/finbot/application/email_links.py)** - Frontend links placed in transactional email.  
  `EmailLinks`:18
- **[finding_service.py](../backend/src/finbot/application/finding_service.py)** - UC-09 steps 4-8: resolve, accept or escalate one finding.  
  `RecordCorrection`:45, `FindingService`:53, `case_summary`:156
- **[password_reset_service.py](../backend/src/finbot/application/password_reset_service.py)** - UC-02 A1.2: forgotten password - request a time-limited link, then set a new password.  
  `PasswordResetService`:26
- **[password_rules.py](../backend/src/finbot/application/password_rules.py)** - Every check a new password must pass, in one place for registration, reset and change.  
  `password_problems`:9
- **[profile_service.py](../backend/src/finbot/application/profile_service.py)** - UC-03 main scenario and A3.3: view and edit profile details, change password.  
  `ProfileUpdate`:39, `ProfileService`:47
- **[reconciliation_consent_participants.py](../backend/src/finbot/application/reconciliation_consent_participants.py)** - UC-03 A2.3 for M3 data: what withdrawing consent does to imports, records and runs.  
  `TransactionConsentParticipant`:30, `FindingConsentParticipant`:66
- **[reconciliation_service.py](../backend/src/finbot/application/reconciliation_service.py)** - UC-08 steps 3 and 10, A2.11: requesting a run, and reading runs back.  
  `ReconciliationService`:44, `owned_run`:119
- **[reconciliation_views.py](../backend/src/finbot/application/reconciliation_views.py)** - UC-08 step 11 and UC-09 steps 1-3: the report, and one finding side by side.  
  `PairedMonth`:34, `RunReport`:47, `CertificateSide`:56, `FindingDetail`:66, `ReconciliationQueryService`:76, `owned_finding`:122
- **[record_access.py](../backend/src/finbot/application/record_access.py)** - Shared checks and reads for the M3 application services.  
  `require_consent`:21, `open_records`:28
- **[registration_service.py](../backend/src/finbot/application/registration_service.py)** - UC-01 Register Account, plus email confirmation (UC-01 step 6, UC-02 A3.3).  
  `RegisterCommand`:38, `RegistrationService`:47
- **[session_issuer.py](../backend/src/finbot/application/session_issuer.py)** - Issuing a session: one short-lived access token plus one rotating refresh token.  
  `SessionTokens`:21, `issue_session`:31
- **[statement_import_service.py](../backend/src/finbot/application/statement_import_service.py)** - A confirmed bank statement's rows become transaction records (FR-DOC-01, UC-07).  
  `StatementImportService`:34, `statement_csv`:59
- **[tax_calculation_service.py](../backend/src/finbot/application/tax_calculation_service.py)** - UC-11 steps 1, 4-6 and 10, A1.5, A2.10, E2.6: offering, requesting and reading calculations.  
  `Prefill`:57, `CalculationOffer`:65, `SalaryTaxRequest`:74, `CalculationView`:85, `TaxCalculationService`:92
- **[tax_consent_participant.py](../backend/src/finbot/application/tax_consent_participant.py)** - UC-03 A2.3 for M5 data: withdrawing consent deletes the user's tax questions and calculations.  
  `TaxConsentParticipant`:24
- **[tax_question_service.py](../backend/src/finbot/application/tax_question_service.py)** - UC-10 steps 1 and 8, A3.8: asking a tax question, and reading answers back.  
  `QueryView`:43, `checked_tax_year`:50, `TaxQuestionService`:57
- **[transaction_import_service.py](../backend/src/finbot/application/transaction_import_service.py)** - UC-07 Import Transaction Records: upload and preview, confirm the mapping, report.  
  `ImportUpload`:59, `ImportPreview`:68, `TransactionImportService`:77, `owned_import`:233, `clean_filename`:243

#### `backend/src/finbot/`

- **[config.py](../backend/src/finbot/config.py)** - Typed runtime configuration, read from the environment exactly once.  
  `LlmProvider`:43, `Environment`:54, `LogLevel`:62, `Settings`:71, `production_problems`:226, `DatabaseSettings`:272, `ModelSettings`:282, `KnowledgeBaseSettings`:295, `AdminSeedSettings`:312, `load_settings`:330

#### `backend/src/finbot/domain/`

- **[document_kinds.py](../backend/src/finbot/domain/document_kinds.py)** - Every kind of document FinBot reads: what it contains and how its parts must agree.  
  `TableLayout`:35, `DocumentKind`:63, `kind_of`:420
- **[email_address.py](../backend/src/finbot/domain/email_address.py)** - Email normalisation, applied before every comparison and every write.  
  `normalize_email`:11
- **[enums.py](../backend/src/finbot/domain/enums.py)** - Closed vocabularies shared across layers.  
  `UserRole`:12, `EmailTokenPurpose`:23, `AuditAction`:30, `LoginFailureReason`:101, `DocumentType`:110, `DocumentStatus`:119, `RejectionReason`:131, `FieldProtection`:142, `JobType`:155, `JobStatus`:165, `ImportFileFormat`:174, `ImportStatus`:182 (+20 more)
- **[exceptions.py](../backend/src/finbot/domain/exceptions.py)** - Domain exception hierarchy.  
  `FinBotError`:23, `ServiceUnavailableError`:35, `InvalidCredentialsError`:42, `InvalidTokenError`:53, `InvalidEmailLinkError`:60, `EmailNotVerifiedError`:71, `PermissionDeniedError`:78, `RateLimitExceededError`:85, `FieldValidationError`:92, `DuplicateEmailError`:105, `ConfirmationRequiredError`:112, `ConsentRequiredError`:119 (+17 more)
- **[field_values.py](../backend/src/finbot/domain/field_values.py)** - Turning text read from a document (or typed by a user) into canonical values.  
  `ValueKind`:40, `ValueFormatError`:56, `western_digits`:65, `normalize`:70, `parse_money`:78, `parse_date`:83, `last_four`:88

#### `backend/src/finbot/domain/models/`

- **[audit.py](../backend/src/finbot/domain/models/audit.py)** - One audit-log entry. Entries outlive the users they describe (SRS section 4.9).  
  `AuditEntry`:15, `document_event`:29, `import_event`:41, `run_event`:53, `finding_event`:65, `retrieval_event`:83, `query_event`:95, `calculation_event`:107
- **[credentials.py](../backend/src/finbot/domain/models/credentials.py)** - Server-side records of issued sessions and single-use email links.  
  `RefreshSession`:17, `EmailToken`:33
- **[document.py](../backend/src/finbot/domain/models/document.py)** - A financial document and its lifecycle (SRS Figure 4.20).  
  `storage_ref_for`:43, `part_ref`:48, `part_context`:53, `can_move`:58, `FinancialDocument`:64
- **[explanation.py](../backend/src/finbot/domain/models/explanation.py)** - A drafted explanation and the Chain-of-Verification verdict on it (UC-10 steps 4-6, FR-VER).  
  `Claim`:26, `Draft`:35, `ClaimCheck`:47, `VerificationOutcome`:57, `evidence_ref`:77, `evidence_listing`:82
- **[extracted_field.py](../backend/src/finbot/domain/models/extracted_field.py)** - One field read from a document, with its confidence and review state (UC-06).  
  `PlainValue`:19, `ProtectedIdentifier`:26, `EncryptedText`:34, `SourceRegion`:44, `IssueSeverity`:58, `ValidationIssue`:66, `ExtractedField`:74
- **[job.py](../backend/src/finbot/domain/models/job.py)** - A background job as recorded in the ``jobs`` table (brief section 7).  
  `Job`:24
- **[knowledge_base.py](../backend/src/finbot/domain/models/knowledge_base.py)** - The tax-law knowledge base: provisions, their dated versions, and published versions of it.  
  `Amendment`:31, `Topic`:40, `ProvisionVersion`:55, `Provision`:91, `KnowledgeBaseVersion`:106, `evidence_id_for`:146, `RetrievedEvidence`:152, `EvidenceRecord`:187
- **[reconciliation.py](../backend/src/finbot/domain/models/reconciliation.py)** - Reconciliation runs, their match results and their findings (UC-08, UC-09).  
  `Thresholds`:44, `ReconciliationRun`:74, `MatchResult`:136, `FieldComparison`:157, `DiscrepancyFinding`:167
- **[tax.py](../backend/src/finbot/domain/models/tax.py)** - Tax questions, tax calculations and their verification results (UC-10, UC-11; SRS Fig 4.14).  
  `question_context`:44, `checked_question`:49, `TaxQuery`:61, `QueryResult`:152, `CalculationStep`:189, `TaxCalculation`:197, `CalculationResult`:255, `VerificationResult`:275, `Conversation`:292, `ConversationItem`:317
- **[transaction.py](../backend/src/finbot/domain/models/transaction.py)** - Transaction imports and the records they produce (UC-07, brief section 7).  
  `import_storage_ref`:59, `import_context`:64, `record_context`:69, `header_signature`:74, `ColumnMapping`:81, `RejectedRow`:106, `TransactionImport`:115, `TransactionRecord`:231
- **[user.py](../backend/src/finbot/domain/models/user.py)** - The account holder and the rules that change its state.  
  `LockoutPolicy`:20, `User`:28

#### `backend/src/finbot/domain/`

- **[name_policy.py](../backend/src/finbot/domain/name_policy.py)** - What a person's full name may contain (UC-01 step 2, UC-03).  
  `NameViolation`:29, `normalize_full_name`:37, `find_name_violations`:47
- **[password_policy.py](../backend/src/finbot/domain/password_policy.py)** - Password strength policy (UC-01 E1.3).  
  `PasswordViolation`:49, `find_password_violations`:62
- **[record_values.py](../backend/src/finbot/domain/record_values.py)** - Reading the cells of an imported record file as dates and amounts (UC-07 step 5).  
  `parse_record_amount`:62, `parse_record_date`:88, `detect_date_format`:112
- **[salary_certificate.py](../backend/src/finbot/domain/salary_certificate.py)** - What a salary certificate contains and how its parts must agree.  
  `FieldSpec`:33, `tax_year_periods`:68, `monthly_field`:78, `field_specs`:83, `spec_for`:93, `check_consistency`:102
- **[tax_year.py](../backend/src/finbot/domain/tax_year.py)** - Tax years, and the single date a question about tax law is answered at.  
  `InvalidTaxYearError`:36, `pakistan_date`:40, `tax_year_of`:45, `tax_year_start`:50, `tax_year_end`:55, `EffectiveDate`:61, `resolve_effective_date`:73

#### `backend/src/finbot/infrastructure/`

- **[clock.py](../backend/src/finbot/infrastructure/clock.py)** - IClock backed by the system clock.  
  `SystemClock`:8

#### `backend/src/finbot/infrastructure/crypto/`

- **[envelope_cipher.py](../backend/src/finbot/infrastructure/crypto/envelope_cipher.py)** - AES-256-GCM envelope encryption (IDocumentCipher).  
  `AesGcmEnvelopeCipher`:26
- **[identifier_digest.py](../backend/src/finbot/infrastructure/crypto/identifier_digest.py)** - HMAC-SHA256 digests of identifiers (IIdentifierProtector).  
  `HmacIdentifierProtector`:17

#### `backend/src/finbot/infrastructure/database/`

- **[admin_insights.py](../backend/src/finbot/infrastructure/database/admin_insights.py)** - The admin overview's detailed pages: accounts, questions, documents, reconciliations.  
  `build_insight`:43
- **[admin_queries.py](../backend/src/finbot/infrastructure/database/admin_queries.py)** - IAdminQueries over PostgreSQL: the admin dashboard's counts and lists.  
  `SqlAdminQueries`:50
- **[base.py](../backend/src/finbot/infrastructure/database/base.py)** - Declarative base shared by every table.  
  `Base`:23, `CreatedAtMixin`:29, `TimestampsMixin`:37

#### `backend/src/finbot/infrastructure/database/repositories/`

- **[audit_repository.py](../backend/src/finbot/infrastructure/database/repositories/audit_repository.py)** - IAuditRepository over PostgreSQL. Append-only; the table's trigger forbids anything else.  
  `SqlAuditRepository`:13
- **[credential_repositories.py](../backend/src/finbot/infrastructure/database/repositories/credential_repositories.py)** - ISessionRepository and IEmailTokenRepository over PostgreSQL.  
  `SqlSessionRepository`:16, `SqlEmailTokenRepository`:89
- **[document_repository.py](../backend/src/finbot/infrastructure/database/repositories/document_repository.py)** - IDocumentRepository over PostgreSQL.  
  `SqlDocumentRepository`:33
- **[job_repository.py](../backend/src/finbot/infrastructure/database/repositories/job_repository.py)** - IJobRepository over PostgreSQL.  
  `SqlJobRepository`:17
- **[knowledge_base_repository.py](../backend/src/finbot/infrastructure/database/repositories/knowledge_base_repository.py)** - IKnowledgeBaseRepository over PostgreSQL.  
  `SqlKnowledgeBaseRepository`:17
- **[reconciliation_repository.py](../backend/src/finbot/infrastructure/database/repositories/reconciliation_repository.py)** - IReconciliationRepository over PostgreSQL.  
  `SqlReconciliationRepository`:39
- **[tax_repository.py](../backend/src/finbot/infrastructure/database/repositories/tax_repository.py)** - ITaxRepository over PostgreSQL.  
  `SqlTaxRepository`:25
- **[transaction_repository.py](../backend/src/finbot/infrastructure/database/repositories/transaction_repository.py)** - ITransactionRepository over PostgreSQL.  
  `SqlTransactionRepository`:32
- **[user_repository.py](../backend/src/finbot/infrastructure/database/repositories/user_repository.py)** - IUserRepository over PostgreSQL.  
  `SqlUserRepository`:18

#### `backend/src/finbot/infrastructure/database/`

- **[session.py](../backend/src/finbot/infrastructure/database/session.py)** - Engine and session factory, built once at the composition root.  
  `build_engine`:16, `build_session_factory`:33

#### `backend/src/finbot/infrastructure/database/tables/`

- **[audit_log_entry.py](../backend/src/finbot/infrastructure/database/tables/audit_log_entry.py)** - ``audit_log_entries`` (brief section 7). Append-only, enforced by a trigger.  
  `AuditLogEntry`:24
- **[credentials.py](../backend/src/finbot/infrastructure/database/tables/credentials.py)** - ``refresh_tokens`` and ``email_tokens`` (brief section 7). Only hashes are stored.  
  `RefreshToken`:23, `EmailToken`:38
- **[document.py](../backend/src/finbot/infrastructure/database/tables/document.py)** - ``financial_documents`` and ``extracted_fields`` (brief section 7, SRS Fig 4.12).  
  `FinancialDocument`:53, `ExtractedField`:93
- **[job.py](../backend/src/finbot/infrastructure/database/tables/job.py)** - ``jobs`` (brief section 7): the durable record of background work.  
  `Job`:18
- **[knowledge_base.py](../backend/src/finbot/infrastructure/database/tables/knowledge_base.py)** - Knowledge-base versions and the evidence retrieved from them (SRS 3.2.4, Fig 4.14).  
  `KnowledgeBaseVersion`:51, `RetrievedEvidence`:83
- **[reconciliation.py](../backend/src/finbot/infrastructure/database/tables/reconciliation.py)** - Reconciliation runs, what they covered, their matches and findings (SRS Fig 4.13).  
  `ReconciliationRun`:58, `ReconciliationRunDocument`:96, `ReconciliationRunImport`:109, `MatchResult`:122, `DiscrepancyFinding`:147
- **[tax.py](../backend/src/finbot/infrastructure/database/tables/tax.py)** - Tax questions, calculations, their citations and verification results (SRS Fig 4.14).  
  `TaxQuery`:70, `TaxCalculation`:137, `QueryCitation`:180, `CalculationCitation`:194, `VerificationResult`:208, `Conversation`:231, `ConversationItem`:248
- **[transaction.py](../backend/src/finbot/infrastructure/database/tables/transaction.py)** - ``transaction_imports`` and ``transaction_records`` (brief section 7, SRS Fig 4.13).  
  `TransactionImport`:53, `TransactionRecord`:106
- **[user.py](../backend/src/finbot/infrastructure/database/tables/user.py)** - ``users`` table (brief section 7, SRS Fig 4.12).  
  `User`:22

#### `backend/src/finbot/infrastructure/database/`

- **[unit_of_work.py](../backend/src/finbot/infrastructure/database/unit_of_work.py)** - IUnitOfWork over one SQLAlchemy session and transaction.  
  `SqlAlchemyUnitOfWork`:39

#### `backend/src/finbot/infrastructure/email/`

- **[arq_outbox.py](../backend/src/finbot/infrastructure/email/arq_outbox.py)** - IEmailOutbox that hands messages to the ARQ worker through Redis.  
  `JobQueue`:25, `ArqEmailOutbox`:37
- **[smtp_sender.py](../backend/src/finbot/infrastructure/email/smtp_sender.py)** - SMTP delivery with fastapi-mail (brief section 3.1), used only by the worker.  
  `EmailDeliveryError`:22, `SmtpSettings`:31, `SmtpEmailSender`:43
- **[templates.py](../backend/src/finbot/infrastructure/email/templates.py)** - Plain-text bodies for every transactional email.  
  `RenderedEmail`:21, `render_email`:28

#### `backend/src/finbot/infrastructure/embedding/`

- **[local_embedding_service.py](../backend/src/finbot/infrastructure/embedding/local_embedding_service.py)** - IEmbeddingService on a local BGE-M3, through sentence-transformers.  
  `LocalEmbeddingService`:65

#### `backend/src/finbot/infrastructure/graph/`

- **[neo4j_knowledge_graph.py](../backend/src/finbot/infrastructure/graph/neo4j_knowledge_graph.py)** - IGraphQuery and IGraphWriter on Neo4j: the temporal tax-law graph (FR-LAW-03).  
  `Neo4jKnowledgeGraph`:114

#### `backend/src/finbot/infrastructure/health/`

- **[store_checks.py](../backend/src/finbot/infrastructure/health/store_checks.py)** - One reachability check per backing store, each raising on failure.  
  `build_postgres_check`:20, `build_redis_check`:34, `build_qdrant_check`:47, `build_neo4j_check`:58
- **[timed_probe.py](../backend/src/finbot/infrastructure/health/timed_probe.py)** - Turns any async reachability check into an ``IHealthProbe`` that never raises.  
  `TimedProbe`:26

#### `backend/src/finbot/infrastructure/llm/`

- **[anthropic_llm_service.py](../backend/src/finbot/infrastructure/llm/anthropic_llm_service.py)** - ILlmService on Claude through Anthropic's own Messages API (the official SDK).  
  `AnthropicLlmService`:43
- **[budgeted_llm_service.py](../backend/src/finbot/infrastructure/llm/budgeted_llm_service.py)** - ILlmService wrapper that stops spending once a dollar budget is used up.  
  `Prices`:34, `BudgetedLlmService`:52
- **[gemini_llm_service.py](../backend/src/finbot/infrastructure/llm/gemini_llm_service.py)** - ILlmService on Google's Gemini API, through the official ``google-genai`` SDK.  
  `GeminiLlmService`:71
- **[json_reply.py](../backend/src/finbot/infrastructure/llm/json_reply.py)** - Reading a JSON object out of a model's reply.  
  `parse_object`:17
- **[openai_compatible_llm_service.py](../backend/src/finbot/infrastructure/llm/openai_compatible_llm_service.py)** - ILlmService on any server that speaks OpenAI's chat-completions protocol.  
  `JsonMode`:38, `EndpointOptions`:48, `OpenAiCompatibleLlmService`:62, `strict_schema`:190
- **[recorded_llm_service.py](../backend/src/finbot/infrastructure/llm/recorded_llm_service.py)** - ILlmService that replays answers a real model gave, for repeatable tests (brief section 9).  
  `RecordingMode`:37, `recording_key`:44, `RecordedLlmService`:50
- **[spend_ledger.py](../backend/src/finbot/infrastructure/llm/spend_ledger.py)** - ISpendLedger over the files BudgetedLlmService writes.  
  `FileSpendLedger`:18
- **[unconfigured_llm_service.py](../backend/src/finbot/infrastructure/llm/unconfigured_llm_service.py)** - ILlmService for a deployment with no model configured: every call is unavailable.  
  `UnconfiguredLlmService`:16
- **[vllm_llm_service.py](../backend/src/finbot/infrastructure/llm/vllm_llm_service.py)** - ILlmService on a vLLM server: the SRS fallback (Table 3.13, local serving of an open model).  
  `VllmLlmService`:23

#### `backend/src/finbot/infrastructure/`

- **[logging.py](../backend/src/finbot/infrastructure/logging.py)** - Structured logging configuration.  
  `configure_logging`:50, `describe_stack`:89, `bind_correlation_id`:101, `clear_log_context`:106, `get_logger`:111
- **[metrics.py](../backend/src/finbot/infrastructure/metrics.py)** - Prometheus metrics for the API and the worker (M6: operations).  
  `exposition`:41

#### `backend/src/finbot/infrastructure/queue/`

- **[arq_job_queue.py](../backend/src/finbot/infrastructure/queue/arq_job_queue.py)** - IJobQueue on ARQ. The ARQ job id is our job id, which makes enqueuing idempotent.  
  `ArqJobQueue`:32

#### `backend/src/finbot/infrastructure/rate_limiting/`

- **[redis_rate_limiter.py](../backend/src/finbot/infrastructure/rate_limiting/redis_rate_limiter.py)** - Fixed-window IRateLimiter on Redis, shared by every API process.  
  `storage_key`:25, `RedisRateLimiter`:30

#### `backend/src/finbot/infrastructure/storage/`

- **[filesystem_blob_store.py](../backend/src/finbot/infrastructure/storage/filesystem_blob_store.py)** - IBlobStore on a local directory (a Docker volume shared by the API and worker).  
  `FilesystemBlobStore`:22

#### `backend/src/finbot/infrastructure/vector/`

- **[qdrant_vector_index.py](../backend/src/finbot/infrastructure/vector/qdrant_vector_index.py)** - IVectorQuery and IVectorIndexWriter on Qdrant (brief section 8).  
  `collection_name`:42, `QdrantVectorIndex`:47

#### `backend/src/finbot/interfaces/`

- **[admin_queries.py](../backend/src/finbot/interfaces/admin_queries.py)** - Read models for the admin dashboard: platform-wide counts and lists.  
  `PlatformCounts`:22, `DailyActivity`:41, `UserRow`:52, `InsightArea`:69, `InsightTile`:79, `InsightBreakdown`:88, `Insight`:96, `AccountState`:111, `UserSort`:121, `UserFilter`:131, `UserPage`:141, `AuditRow`:149 (+3 more)
- **[blob_store.py](../backend/src/finbot/interfaces/blob_store.py)** - Contract for storing opaque bytes by reference.  
  `BlobNotFoundError`:13, `IBlobStore`:17
- **[clock.py](../backend/src/finbot/interfaces/clock.py)** - Time as a dependency, so every expiry and lockout rule is testable to the second.  
  `IClock`:9
- **[consent_withdrawal.py](../backend/src/finbot/interfaces/consent_withdrawal.py)** - Extension point for UC-03 A2.3: each aggregate holding user content takes part.  
  `IConsentWithdrawalParticipant`:17
- **[document_cipher.py](../backend/src/finbot/interfaces/document_cipher.py)** - Contract for envelope encryption of documents at rest (brief section 3.1).  
  `CipherIntegrityError`:15, `DataKey`:20, `IDocumentCipher`:27
- **[email_outbox.py](../backend/src/finbot/interfaces/email_outbox.py)** - Contract for sending transactional email without blocking the request.  
  `EmailKind`:15, `OutboundEmail`:28, `IEmailOutbox`:41
- **[embedding_service.py](../backend/src/finbot/interfaces/embedding_service.py)** - Contract for turning text into vectors (brief section 8, UC-08 step 6).  
  `EmbeddingUnavailableError`:16, `IEmbeddingService`:20
- **[health_probe.py](../backend/src/finbot/interfaces/health_probe.py)** - Contract for checking that a backing store is reachable.  
  `ProbeStatus`:15, `ProbeResult`:23, `IHealthProbe`:32
- **[human_check.py](../backend/src/finbot/interfaces/human_check.py)** - Telling people from bots at sign-up and sign-in (Google reCAPTCHA).  
  `IHumanCheck`:8, `NoHumanCheck`:21
- **[identifier_protector.py](../backend/src/finbot/interfaces/identifier_protector.py)** - Contract for holding identifiers so they can be matched but not read.  
  `IIdentifierProtector`:13
- **[job_queue.py](../backend/src/finbot/interfaces/job_queue.py)** - Contract for handing recorded jobs to the background worker.  
  `IJobQueue`:13
- **[knowledge_graph.py](../backend/src/finbot/interfaces/knowledge_graph.py)** - Contract for the temporal tax-law graph (brief section 8, FR-LAW-03).  
  `GraphUnavailableError`:22, `CitedVersion`:27, `IGraphQuery`:34, `IGraphWriter`:60
- **[llm_service.py](../backend/src/finbot/interfaces/llm_service.py)** - Contract for the language model (brief section 8): the only way any code reaches one.  
  `LlmUnavailableError`:21, `LlmResponse`:26, `ILlmService`:36
- **[ocr_engine.py](../backend/src/finbot/interfaces/ocr_engine.py)** - Contract for local OCR and layout analysis (brief section 8, UC-04 step 4).  
  `OcrEngineError`:13, `BoundingBox`:18, `OcrLine`:48, `OcrPage`:57, `OcrResult`:67, `IOcrEngine`:78
- **[password_hasher.py](../backend/src/finbot/interfaces/password_hasher.py)** - Password hashing contract. Implementations must salt per password (NFR-DAT-02).  
  `IPasswordHasher`:8
- **[password_screen.py](../backend/src/finbot/interfaces/password_screen.py)** - Contract for screening a new password beyond the fixed rules of the domain policy.  
  `IPasswordScreen`:15
- **[pii_masker.py](../backend/src/finbot/interfaces/pii_masker.py)** - Contract for local PII detection and masking (UC-05, brief section 8).  
  `PiiMaskingError`:15, `PiiType`:19, `MaskedSpan`:37, `MaskedText`:46, `IPiiMasker`:53
- **[rate_limiter.py](../backend/src/finbot/interfaces/rate_limiter.py)** - Contract for throttling repeated attempts (UC-02 qualities: rate limiting).  
  `IRateLimiter`:8

#### `backend/src/finbot/interfaces/repositories/`

- **[audit_repository.py](../backend/src/finbot/interfaces/repositories/audit_repository.py)** - Persistence contract for the append-only audit log.  
  `IAuditRepository`:10
- **[document_repository.py](../backend/src/finbot/interfaces/repositories/document_repository.py)** - Contract for the document aggregate: a document and its extracted fields.  
  `IDocumentRepository`:13
- **[email_token_repository.py](../backend/src/finbot/interfaces/repositories/email_token_repository.py)** - Persistence contract for single-use email links.  
  `IEmailTokenRepository`:13
- **[job_repository.py](../backend/src/finbot/interfaces/repositories/job_repository.py)** - Contract for the durable record of background jobs.  
  `IJobRepository`:13
- **[knowledge_base_repository.py](../backend/src/finbot/interfaces/repositories/knowledge_base_repository.py)** - Persistence contract for knowledge-base versions and retrieved evidence.  
  `IKnowledgeBaseRepository`:12
- **[reconciliation_repository.py](../backend/src/finbot/interfaces/repositories/reconciliation_repository.py)** - Contract for the reconciliation aggregate: a run, its matches and its findings.  
  `IReconciliationRepository`:12
- **[session_repository.py](../backend/src/finbot/interfaces/repositories/session_repository.py)** - Persistence contract for refresh sessions.  
  `ISessionRepository`:12
- **[tax_repository.py](../backend/src/finbot/interfaces/repositories/tax_repository.py)** - Persistence contract for tax questions, calculations and verification results.  
  `ITaxRepository`:18
- **[transaction_repository.py](../backend/src/finbot/interfaces/repositories/transaction_repository.py)** - Contract for the transaction aggregate: imports and the records they produced.  
  `ITransactionRepository`:13
- **[unit_of_work.py](../backend/src/finbot/interfaces/repositories/unit_of_work.py)** - One transaction spanning every repository a use case touches.  
  `IUnitOfWork`:26
- **[user_repository.py](../backend/src/finbot/interfaces/repositories/user_repository.py)** - Persistence contract for the User aggregate.  
  `IUserRepository`:11

#### `backend/src/finbot/interfaces/`

- **[token_service.py](../backend/src/finbot/interfaces/token_service.py)** - Contract for access tokens (signed, short-lived) and opaque secrets (stored hashed).  
  `AccessTokenClaims`:14, `IssuedAccessToken`:24, `OpaqueToken`:32, `ITokenService`:39
- **[vector_index.py](../backend/src/finbot/interfaces/vector_index.py)** - Contract for the vector index of provision versions and topics (brief section 8).  
  `VectorIndexUnavailableError`:24, `EvidenceChunk`:29, `TopicMatch`:37, `IVectorQuery`:44, `IVectorIndexWriter`:75

#### `backend/src/finbot/jobs/`

- **[prepare_models.py](../backend/src/finbot/jobs/prepare_models.py)** - Fetch the local model weights: ``python -m finbot.jobs.prepare_models``.  
  `main`:26
- **[publish_knowledge_base.py](../backend/src/finbot/jobs/publish_knowledge_base.py)** - Publish the curated corpus: ``python -m finbot.jobs.publish_knowledge_base``.  
  `publish`:34, `main`:60

#### `backend/src/finbot/jobs/tasks/`

- **[document_ingestion.py](../backend/src/finbot/jobs/tasks/document_ingestion.py)** - Background job: ingest one uploaded document (UC-04 steps 4-10).  
  `run_document_ingestion`:17
- **[email.py](../backend/src/finbot/jobs/tasks/email.py)** - Background job: deliver one transactional email, retrying on failure.  
  `EmailSender`:25, `retry_delay_seconds`:33, `send_transactional_email`:38
- **[maintenance.py](../backend/src/finbot/jobs/tasks/maintenance.py)** - Cron: the minute-by-minute sweep that keeps background work moving.  
  `SweeperLike`:38, `ExpiringImports`:46, `sweep_background_work`:54
- **[reconciliation.py](../backend/src/finbot/jobs/tasks/reconciliation.py)** - Background jobs for M3: store an import's rows (UC-07) and run a reconciliation (UC-08).  
  `run_transaction_import`:13, `run_reconciliation`:18
- **[runner_task.py](../backend/src/finbot/jobs/tasks/runner_task.py)** - The one thing every runner-backed task does: run once, then defer or finish.  
  `RunnerLike`:23, `run_once`:31
- **[tax.py](../backend/src/finbot/jobs/tasks/tax.py)** - Background jobs for M5: answer a tax question (UC-10) and run a tax calculation (UC-11).  
  `run_tax_question`:13, `run_tax_calculation`:18

#### `backend/src/finbot/jobs/`

- **[worker.py](../backend/src/finbot/jobs/worker.py)** - ARQ worker entrypoint: ``python -m finbot.jobs.worker``.  
  `ImportRunnerLike`:132, `WorkerRunners`:141, `log_worker_heartbeat`:152, `build_worker_settings`:161, `worker_redis_settings`:236, `build_email_sender`:249, `build_llm`:264, `build_runners`:314, `main`:405

#### `backend/src/finbot/`

- **[main.py](../backend/src/finbot/main.py)** - Composition root: the one place that reads configuration and wires implementations.  
  `build_health_probes`:118, `Services`:138, `build_services`:148, `create_app`:337

#### `backend/src/finbot/orchestration/`

- **[evidence_retrieval.py](../backend/src/finbot/orchestration/evidence_retrieval.py)** - UC-12 Retrieve FBR Evidence, as the use cases that include it call it.  
  `RetrievalDeclinedError`:44, `RetrievalRequest`:55, `RetrievalOutcome`:69, `EvidenceRetrieval`:89
- **[import_runner.py](../backend/src/finbot/orchestration/import_runner.py)** - Storing a confirmed import's rows in batches (UC-07 steps 5-8, E3.5, E4.6).  
  `ImportGoneError`:63, `ImportDependencies`:68, `ImportRunner`:77
- **[ingestion_graph.py](../backend/src/finbot/orchestration/ingestion_graph.py)** - The document ingestion graph: UC-04 steps 4-10 and UC-05 (brief section 2).  
  `accepted_or_rejected`:39, `route_on_confidence`:47, `build_ingestion_graph`:57
- **[ingestion_runner.py](../backend/src/finbot/orchestration/ingestion_runner.py)** - Runs the ingestion graph for one job and keeps the ``jobs`` record true.  
  `IngestionRunner`:43
- **[job_records.py](../backend/src/finbot/orchestration/job_records.py)** - Keeping the ``jobs`` table true for every kind of background work.  
  `RunOutcome`:27, `RunResult`:37, `retry_after`:44, `start_job`:49, `finish_job`:61, `JobSweeper`:71
- **[knowledge_base_publisher.py](../backend/src/finbot/orchestration/knowledge_base_publisher.py)** - Publish the curated corpus as the active knowledge-base version.  
  `PublicationError`:44, `PublishAction`:48, `PublishResult`:57, `KnowledgeBasePublisher`:64

#### `backend/src/finbot/orchestration/nodes/ingestion/`

- **[check_quality.py](../backend/src/finbot/orchestration/nodes/ingestion/check_quality.py)** - Node: render the pages and refuse unreadable or poor scans (UC-04 E1.2, E2.2).  
  `CheckQuality`:16
- **[classify_document.py](../backend/src/finbot/orchestration/nodes/ingestion/classify_document.py)** - Node: UC-04 step 6, confirm the document is the kind the user selected.  
  `ClassifyDocument`:10
- **[dependencies.py](../backend/src/finbot/orchestration/nodes/ingestion/dependencies.py)** - What the ingestion nodes need, injected once by the composition root.  
  `DocumentGoneError`:25, `IngestionDependencies`:30
- **[extract_fields.py](../backend/src/finbot/orchestration/nodes/ingestion/extract_fields.py)** - Node: UC-04 steps 7-9, extract, normalise, validate, score and protect fields.  
  `ExtractFields`:19
- **[load_document.py](../backend/src/finbot/orchestration/nodes/ingestion/load_document.py)** - Node: fetch and decrypt the uploaded file, in memory only.  
  `LoadDocument`:13
- **[mask_pii.py](../backend/src/finbot/orchestration/nodes/ingestion/mask_pii.py)** - Node: UC-05, mask the recognised text and keep the masked copy (UC-04 step 5).  
  `MaskPii`:20
- **[recognize_text.py](../backend/src/finbot/orchestration/nodes/ingestion/recognize_text.py)** - Node: local OCR and layout (UC-04 step 4). A failure propagates so the job retries.  
  `RecognizeText`:9
- **[record_outcome.py](../backend/src/finbot/orchestration/nodes/ingestion/record_outcome.py)** - Nodes: persist how the run ended - Extracted, NeedsReview (UC-04 step 10) or Rejected.  
  `RecordOutcome`:19, `RejectDocument`:55

#### `backend/src/finbot/orchestration/nodes/reasoning/`

- **[calculation.py](../backend/src/finbot/orchestration/nodes/reasoning/calculation.py)** - Nodes: UC-11 steps 2-10, from the confirmed inputs to the recorded result.  
  `StartCalculation`:71, `RetrieveForCalculation`:94, `SelectRule`:124, `ExecuteRule`:142, `CrossCheck`:161, `ExplainResult`:189, `VerifyExplanation`:212, `RecordCalculation`:254
- **[dependencies.py](../backend/src/finbot/orchestration/nodes/reasoning/dependencies.py)** - What the question and calculation nodes need, injected once by the composition root.  
  `SubjectGoneError`:19, `ReasoningDependencies`:24
- **[question.py](../backend/src/finbot/orchestration/nodes/reasoning/question.py)** - Nodes: UC-10 steps 2-7, from the sealed question to the recorded answer.  
  `PrepareQuestion`:73, `RouteQuestion`:128, `TranslateQuestion`:137, `RetrieveForQuestion`:156, `DraftAnswer`:244, `VerifyAnswer`:270, `RecordAnswer`:318
- **[records.py](../backend/src/finbot/orchestration/nodes/reasoning/records.py)** - What the question and calculation graphs store besides the result itself.  
  `evidence_summary`:25, `case_summary`:38, `cited_evidence_ids`:53, `verification_notes`:61

#### `backend/src/finbot/orchestration/nodes/reconciliation/`

- **[dependencies.py](../backend/src/finbot/orchestration/nodes/reconciliation/dependencies.py)** - What the reconciliation nodes need, injected once by the composition root.  
  `RunGoneError`:18, `RunInputsGoneError`:22, `ReconciliationDependencies`:27
- **[load_inputs.py](../backend/src/finbot/orchestration/nodes/reconciliation/load_inputs.py)** - Node: UC-08 steps 4-5, gather the run's documents and records and block them.  
  `LoadInputs`:35
- **[match.py](../backend/src/finbot/orchestration/nodes/reconciliation/match.py)** - Nodes: UC-08 step 6, the three matchers, run as parallel branches of the graph.  
  `ExactMatch`:34, `FuzzyMatch`:43, `SemanticMatch`:52, `masked_texts`:72
- **[record_results.py](../backend/src/finbot/orchestration/nodes/reconciliation/record_results.py)** - Nodes: UC-08 steps 7-10, join the matchers, classify, and store the report.  
  `Reconcile`:24, `RecordResults`:42

#### `backend/src/finbot/orchestration/`

- **[reasoning_graph.py](../backend/src/finbot/orchestration/reasoning_graph.py)** - The question and calculation graphs: UC-10 and UC-11 (brief section 2).  
  `build_question_graph`:67, `build_calculation_graph`:84
- **[reasoning_runner.py](../backend/src/finbot/orchestration/reasoning_runner.py)** - Runs the question and calculation graphs for one job and keeps the ``jobs`` record true.  
  `QuestionRunner`:97, `CalculationRunner`:126
- **[reasoning_state.py](../backend/src/finbot/orchestration/reasoning_state.py)** - The typed states the question and calculation graphs pass from node to node.  
  `QuestionState`:23, `CalculationState`:38
- **[reconciliation_graph.py](../backend/src/finbot/orchestration/reconciliation_graph.py)** - The reconciliation graph: UC-08 steps 4-10 (brief section 2).  
  `build_reconciliation_graph`:32
- **[reconciliation_runner.py](../backend/src/finbot/orchestration/reconciliation_runner.py)** - Runs the reconciliation graph for one job and keeps the ``jobs`` record true.  
  `ReconciliationRunner`:40
- **[reconciliation_state.py](../backend/src/finbot/orchestration/reconciliation_state.py)** - The typed state the reconciliation graph passes from node to node.  
  `ReconciliationState`:20
- **[rule_self_check.py](../backend/src/finbot/orchestration/rule_self_check.py)** - UC-11 E3.3: report every rule version blocked by its own worked cases, at worker start.  
  `alert_text`:28, `report_blocked_rules`:40
- **[state.py](../backend/src/finbot/orchestration/state.py)** - The typed state the ingestion graph passes from node to node.  
  `IngestionState`:19

#### `backend/src/finbot/security/`

- **[password_hasher.py](../backend/src/finbot/security/password_hasher.py)** - bcrypt password hashing, called directly (see docs/decisions.md for why not passlib).  
  `PasswordTooLongError`:20, `BcryptPasswordHasher`:24
- **[password_screen.py](../backend/src/finbot/security/password_screen.py)** - Password screening: guessability (zxcvbn) and known breaches (Pwned Passwords).  
  `PasswordScreen`:44
- **[recaptcha.py](../backend/src/finbot/security/recaptcha.py)** - Google reCAPTCHA v2 ("I'm not a robot") verification.  
  `RecaptchaHumanCheck`:25
- **[token_service.py](../backend/src/finbot/security/token_service.py)** - Signed access tokens (PyJWT, HS256) and random opaque secrets.  
  `JwtTokenService`:32

#### `backend/src/finbot/services/document_intelligence/`

- **[confidence_scorer.py](../backend/src/finbot/services/document_intelligence/confidence_scorer.py)** - How sure FinBot is of one extracted value (FR-DOC-05).  
  `legibility`:32, `score`:47
- **[document_classifier.py](../backend/src/finbot/services/document_intelligence/document_classifier.py)** - UC-04 step 6: is this document what the user said it is?  
  `classify`:29, `is_kind`:53
- **[field_extractor.py](../backend/src/finbot/services/document_intelligence/field_extractor.py)** - Reading salary-certificate fields out of OCR lines (UC-04 step 7, FR-DOC-03).  
  `RawField`:108, `extract_salary_certificate`:128, `extract_document`:377, `labels_found`:574
- **[field_normalizer.py](../backend/src/finbot/services/document_intelligence/field_normalizer.py)** - Normalising extracted text and applying the validation rules (UC-04 steps 8-9).  
  `CheckedField`:26, `normalize_value`:34, `check_fields`:42, `consistency_warnings`:64
- **[field_protection.py](../backend/src/finbot/services/document_intelligence/field_protection.py)** - Turning canonical values into what may be stored, and back for display.  
  `FieldProtector`:27
- **[generic_references.py](../backend/src/finbot/services/document_intelligence/generic_references.py)** - Words that refer to a person without identifying anyone: "I", "my employer", "salaried person".  
  `is_generic_reference`:58
- **[image_quality.py](../backend/src/finbot/services/document_intelligence/image_quality.py)** - UC-04 E2.2: is a scan good enough to read?  
  `QualityAssessment`:34, `sharpness`:41, `contrast`:54, `assess`:59
- **[ocr_engine.py](../backend/src/finbot/services/document_intelligence/ocr_engine.py)** - IOcrEngine with PaddleOCR, run locally in-process (SRS Table 3.13).  
  `OcrModels`:45, `PaddleOcrEngine`:59
- **[page_renderer.py](../backend/src/finbot/services/document_intelligence/page_renderer.py)** - Turning an uploaded PDF or image into page images.  
  `UnreadableDocumentError`:33, `PageImage`:38, `detect_mime_type`:61, `count_pages`:66, `render_pages`:77
- **[pii_masker.py](../backend/src/finbot/services/document_intelligence/pii_masker.py)** - IPiiMasker: GLiNER plus deterministic patterns, run locally (UC-05).  
  `GlinerPiiMasker`:72, `find_pattern_spans`:138, `apply_masks`:145
- **[text_matching.py](../backend/src/finbot/services/document_intelligence/text_matching.py)** - Comparing OCR text with known labels despite OCR noise and Urdu spelling variants.  
  `fold`:23, `similarity`:29, `best_similarity`:34, `leading_similarity`:39, `label_part`:56

#### `backend/src/finbot/services/reasoning/`

- **[calculation_types.py](../backend/src/finbot/services/reasoning/calculation_types.py)** - UC-11 steps 1, 4 and 6: the calculations FinBot offers, the inputs each needs, their checks.  
  `InputKind`:27, `InputSpec`:35, `CalculationType`:47, `checked_salary_inputs`:91, `stored_inputs`:104, `inputs_from_stored`:115
- **[explanation_drafter.py](../backend/src/finbot/services/reasoning/explanation_drafter.py)** - UC-10 step 4 and UC-11 step 9: draft an explanation from the evidence - the only LLM caller here.  
  `Exchange`:107, `WorkingLine`:115, `ExplanationDrafter`:122
- **[general_replier.py](../backend/src/finbot/services/reasoning/general_replier.py)** - Everyday messages: a greeting, thanks, "what can you do?", general knowledge.  
  `GeneralReplier`:49
- **[question_translator.py](../backend/src/finbot/services/reasoning/question_translator.py)** - UC-10 step 2: every question, put into plain English before anything reasons on it.  
  `QuestionTranslator`:31
- **[router.py](../backend/src/finbot/services/reasoning/router.py)** - UC-10 step 2: a masked question's language, its tax year, and whether it asks for a figure.  
  `Route`:161, `detect_language`:169, `tax_year_in`:182, `route`:189
- **[rule_registry.py](../backend/src/finbot/services/reasoning/rule_registry.py)** - Every rule version FinBot can run, each proven by its own worked cases first (UC-11 E3.3).  
  `RuleUnavailableError`:40, `BlockedRule`:53, `RuleRegistry`:61

#### `backend/src/finbot/services/reasoning/rules/`

- **[base.py](../backend/src/finbot/services/reasoning/rules/base.py)** - What every tax rule is: a versioned, deterministic calculation that carries its own proof.  
  `RuleInputError`:31, `UnsupportedScenarioError`:41, `Slab`:46, `SalaryTaxInputs`:56, `Step`:65, `RuleResult`:73, `WorkedCase`:82, `SalaryTaxRule`:91, `checked_amount`:176
- **[salary_tax_ty2023_v1.py](../backend/src/finbot/services/reasoning/rules/salary_tax_ty2023_v1.py)** - Salary tax, tax year 2023 (1 July 2022 - 30 June 2023), version 1.
- **[salary_tax_ty2024_v1.py](../backend/src/finbot/services/reasoning/rules/salary_tax_ty2024_v1.py)** - Salary tax, tax year 2024 (1 July 2023 - 30 June 2024), version 1.
- **[salary_tax_ty2025_v1.py](../backend/src/finbot/services/reasoning/rules/salary_tax_ty2025_v1.py)** - Salary tax, tax year 2025 (1 July 2024 - 30 June 2025), version 1.
- **[salary_tax_ty2026_v1.py](../backend/src/finbot/services/reasoning/rules/salary_tax_ty2026_v1.py)** - Salary tax, tax year 2026 (1 July 2025 - 30 June 2026), version 1.
- **[salary_tax_ty2027_v1.py](../backend/src/finbot/services/reasoning/rules/salary_tax_ty2027_v1.py)** - Salary tax, tax year 2027 (1 July 2026 - 30 June 2027), version 1.

#### `backend/src/finbot/services/reconciliation/`

- **[alignment.py](../backend/src/finbot/services/reconciliation/alignment.py)** - Aligning records from several sources before they are compared (FR-REC-01).  
  `AlignedRecords`:30, `align_sources`:37
- **[certificate_figures.py](../backend/src/finbot/services/reconciliation/certificate_figures.py)** - What a confirmed salary certificate says, as the figures reconciliation compares.  
  `CertificateFigures`:44, `certificate_figures`:67
- **[certificate_findings.py](../backend/src/finbot/services/reconciliation/certificate_findings.py)** - TAX_FIELD_MISMATCH: documents that disagree with themselves or each other.  
  `confirmed_warnings`:37, `tax_field_mismatches`:58
- **[column_mapper.py](../backend/src/finbot/services/reconciliation/column_mapper.py)** - Proposing how a file's columns map onto the record fields (UC-07 step 3).  
  `normalise_header`:53, `suggest_mapping`:59
- **[discrepancy_classifier.py](../backend/src/finbot/services/reconciliation/discrepancy_classifier.py)** - UC-08 steps 7-9: pair expected entries with records, then classify and explain.  
  `ReconciliationResult`:34, `reconcile`:43
- **[document_figures.py](../backend/src/finbot/services/reconciliation/document_figures.py)** - What a confirmed withholding certificate or invoice expects to see in the records.  
  `ConfirmedWarning`:42, `DocumentFigures`:51, `document_figures`:66
- **[exact_matcher.py](../backend/src/finbot/services/reconciliation/exact_matcher.py)** - The exact matcher: same payer key, same amount, inside the pay window.  
  `exact_scores`:18
- **[explanations.py](../backend/src/finbot/services/reconciliation/explanations.py)** - Plain-language explanations of findings, built from the compared fields (FR-REC-05).  
  `money`:36, `month_name`:41, `day`:47, `Wording`:53, `wording`:71, `missing`:107, `inconsistent_amount`:119, `alternate_paid`:155, `confirmed_warning`:187, `duplicate`:195, `totals_disagree`:204, `total_not_sum`:212 (+2 more)
- **[fuzzy_matcher.py](../backend/src/finbot/services/reconciliation/fuzzy_matcher.py)** - The fuzzy matcher: payer recognised by name similarity (RapidFuzz).  
  `fuzzy_scores`:17
- **[matching.py](../backend/src/finbot/services/reconciliation/matching.py)** - What the matchers compare, how candidates are blocked, and how a pair is scored.  
  `ExpectedEntry`:58, `CandidateRecord`:92, `CandidatePair`:111, `MethodScore`:119, `entry_ref`:139, `pay_window`:144, `candidate_pairs`:153, `amount_closeness`:171, `entry_amount_closeness`:179, `date_closeness`:187, `pair_score`:203, `scored`:210
- **[names.py](../backend/src/finbot/services/reconciliation/names.py)** - Comparing an employer's name with what a bank statement calls it.  
  `identity_key`:44, `folded_name`:49, `contains_key`:55, `initials`:62, `name_similarity`:67
- **[recheck.py](../backend/src/finbot/services/reconciliation/recheck.py)** - Re-checking one finding after the user corrects its record (UC-09 step 5, A2.5).  
  `RecheckOutcome`:26, `recheck`:33
- **[record_crypto.py](../backend/src/finbot/services/reconciliation/record_crypto.py)** - Sealing a record's free text under its import's data key, and opening it again.  
  `RecordSealer`:22
- **[record_file.py](../backend/src/finbot/services/reconciliation/record_file.py)** - Reading an uploaded record file into a header row and text cells (UC-07 steps 1-2).  
  `RecordRow`:48, `RecordTable`:56, `detect_file_format`:68, `read_record_file`:77
- **[record_findings.py](../backend/src/finbot/services/reconciliation/record_findings.py)** - Findings about the records: missing, inconsistent, duplicate, unusual (FR-REC-03).  
  `RecordEvidence`:44, `missing`:87, `inconsistent_amounts`:123, `duplicates`:202, `unusual_patterns`:235, `severity_for`:296
- **[record_rows.py](../backend/src/finbot/services/reconciliation/record_rows.py)** - Validating every row against the confirmed mapping (UC-07 steps 5-7, E3.5, A2.7).  
  `ParsedRecord`:44, `RowRejection`:57, `RowVerdicts`:65, `validate_rows`:79, `rejected_rows_file`:96
- **[scorer.py](../backend/src/finbot/services/reconciliation/scorer.py)** - Merging the three matchers' results and pairing months with records (UC-08 step 7).  
  `Assignment`:33, `merge`:42, `best_per_pair`:52, `assign`:62, `match_results`:86
- **[semantic_matcher.py](../backend/src/finbot/services/reconciliation/semantic_matcher.py)** - The semantic matcher: payer recognised by meaning, with BGE-M3 embeddings.  
  `worth_embedding`:48, `entry_text`:54, `record_text`:59, `SemanticMatcher`:64

#### `backend/src/finbot/services/retrieval/`

- **[corpus.py](../backend/src/finbot/services/retrieval/corpus.py)** - The curated corpus file, read and checked before anything is indexed.  
  `CorpusError`:30, `Corpus`:35, `load_corpus`:52
- **[embedding_texts.py](../backend/src/finbot/services/retrieval/embedding_texts.py)** - The text embedded for each provision version and topic.  
  `version_text`:15, `topic_text`:20
- **[evidence_assembler.py](../backend/src/finbot/services/retrieval/evidence_assembler.py)** - UC-12 steps 5-6: merge what every route found, rank it once, and return the best.  
  `EvidencePool`:59
- **[retriever.py](../backend/src/finbot/services/retrieval/retriever.py)** - UC-12 steps 2-6: find the provisions relevant to a masked question, as in force on one date.  
  `RetrievalUnavailableError`:81, `EvidenceQuery`:86, `EvidenceSet`:101, `EvidenceRetriever`:108
- **[topic_lookup.py](../backend/src/finbot/services/retrieval/topic_lookup.py)** - Which topics a question names, by the words it uses (UC-12 E2.3).  
  `detect_topics`:18

#### `backend/src/finbot/services/verification/`

- **[claim_checker.py](../backend/src/finbot/services/verification/claim_checker.py)** - The checks on a draft that need no model: each failure is a stable reason code.  
  `evidence_figures`:30, `check_draft`:40
- **[figures.py](../backend/src/finbot/services/verification/figures.py)** - The figures in a text, so a draft can be checked never to state one the evidence lacks (R2).  
  `figures`:87, `figures_in_words`:112, `known_figures`:138
- **[verification_service.py](../backend/src/finbot/services/verification/verification_service.py)** - UC-10 steps 5-6, UC-11 step 9: Chain-of-Verification over a draft (FR-VER-01, FR-VER-02).  
  `VerificationService`:89

### Frontend

#### `frontend/src/features/admin/api/`

- **[adminApi.ts](../frontend/src/features/admin/api/adminApi.ts)** - The admin dashboard's calls. The server refuses every one of them unless the  
  `Overview`:7, `AdminUser`:8, `UserPage`:9, `AuditEntry`:10, `Escalation`:11, `Insight`:12, `InsightArea`:13, `Role`:14, `AccountAction`:15, `ADMIN_QUERY_KEY`:17, `fetchInsight`:28, `fetchOverview`:32 (+7 more)

#### `frontend/src/features/admin/pages/`

- **[AdminSections.tsx](../frontend/src/features/admin/pages/AdminSections.tsx)** - The admin dashboard's sections: what is happening on FinBot and the controls a

#### `frontend/src/features/auth/api/`

- **[authApi.ts](../frontend/src/features/auth/api/authApi.ts)** - UC-01 and UC-02 calls that do not start a session. Signing in and out live in  
  `RegistrationRequest`:6, `PasswordResetConfirmation`:7, `register`:18, `verifyEmail`:23, `requestPasswordReset`:28, `confirmPasswordReset`:33

#### `frontend/src/features/auth/components/`

- **[AuthPage.tsx](../frontend/src/features/auth/components/AuthPage.tsx)** - The frame shared by the sign-in, registration and link pages: the form on  
  `AuthPage`:76

#### `frontend/src/features/auth/`

- **[formSchemas.ts](../frontend/src/features/auth/formSchemas.ts)** - Client-side checks give instant feedback only; the server re-checks every  
  `registrationSchema`:18, `loginSchema`:28, `resetRequestSchema`:33, `newPasswordSchema`:37, `RegistrationValues`:41, `LoginValues`:42, `ResetRequestValues`:43, `NewPasswordValues`:44, `toRegistrationRequest`:47

#### `frontend/src/features/auth/pages/`

- **[ForgotPasswordPage.tsx](../frontend/src/features/auth/pages/ForgotPasswordPage.tsx)** - UC-02 A1.2, first half: ask for a reset link. The confirmation is worded so  
  `ForgotPasswordPage`:17
- **[LoginPage.tsx](../frontend/src/features/auth/pages/LoginPage.tsx)** - UC-02 Log In. Every failure reads the same (E1.3), so the page never hints  
  `LoginPage`:39
- **[RegisterPage.tsx](../frontend/src/features/auth/pages/RegisterPage.tsx)** - UC-01 Register Account. The confirmation message is the same whether or not  
  `RegisterPage`:38
- **[ResetPasswordPage.tsx](../frontend/src/features/auth/pages/ResetPasswordPage.tsx)** - UC-02 A1.2, second half: choose a new password with the emailed token.  
  `ResetPasswordPage`:22
- **[VerifyEmailPage.tsx](../frontend/src/features/auth/pages/VerifyEmailPage.tsx)** - UC-01: the page the confirmation email links to. The token is read from the  
  `VerifyEmailPage`:15

#### `frontend/src/features/documents/api/`

- **[documentsApi.ts](../frontend/src/features/documents/api/documentsApi.ts)** - UC-04 and UC-06 calls. The upload sends the file itself as the request body  
  `DocumentSummary`:7, `DocumentDetail`:8, `DocumentField`:9, `FieldCheck`:10, `DocumentStatus`:11, `DocumentType`:12, `RejectionReason`:13, `DOCUMENTS_QUERY_KEY`:15, `documentQueryKey`:16, `PROCESSING_STATUSES`:19, `UploadRequest`:29, `uploadDocument`:36 (+7 more)

#### `frontend/src/features/documents/components/`

- **[DocumentList.tsx](../frontend/src/features/documents/components/DocumentList.tsx)**  
  `DocumentList`:10
- **[FieldEditor.tsx](../frontend/src/features/documents/components/FieldEditor.tsx)** - UC-06 steps 5-6 for one field: check a value with the server's own rules,  
  `FieldEditor`:19
- **[FieldList.tsx](../frontend/src/features/documents/components/FieldList.tsx)** - UC-06 step 2: every field with its value and confidence, flagged ones marked.  
  `FieldList`:16
- **[SourcePreview.tsx](../frontend/src/features/documents/components/SourcePreview.tsx)** - UC-06 step 4: the page the value was read from, with its region outlined,  
  `SourcePreview`:15
- **[StatusBadge.tsx](../frontend/src/features/documents/components/StatusBadge.tsx)**  
  `StatusBadge`:15
- **[UploadForm.tsx](../frontend/src/features/documents/components/UploadForm.tsx)** - UC-04 steps 1-3 and FR-DOC-01: choose the kind of document, the tax year and the file. The type and size are  
  `latestCompletedTaxYear`:20, `UploadForm`:39

#### `frontend/src/features/documents/`

- **[documentWording.ts](../frontend/src/features/documents/documentWording.ts)** - What the user reads for each field, state, rejection reason and validation code.  
  `DOCUMENT_TYPE_LABELS`:5, `documentTitle`:13, `STATUS_LABELS`:17, `REJECTION_MESSAGES`:27, `describeIssue`:61, `itemParts`:119, `monthlyParts`:152, `periodLabel`:162, `fieldLabel`:168
- **[fieldDisplay.ts](../frontend/src/features/documents/fieldDisplay.ts)** - How a field's value is shown: amounts grouped in rupees, identifiers only by  
  `currentValue`:32, `displayValue`:37, `editableText`:51

#### `frontend/src/features/documents/pages/`

- **[DocumentReviewPage.tsx](../frontend/src/features/documents/pages/DocumentReviewPage.tsx)** - UC-06 Review Extracted Fields. While the worker reads the document the page  
  `DocumentReviewPage`:29
- **[DocumentsPage.tsx](../frontend/src/features/documents/pages/DocumentsPage.tsx)** - UC-04: upload a certificate and follow it through processing.  
  `POLL_INTERVAL_MS`:11, `DocumentsPage`:13

#### `frontend/src/features/profile/api/`

- **[profileApi.ts](../frontend/src/features/profile/api/profileApi.ts)** - UC-03 calls. Every one acts on the signed-in user; there is no user id to send.  
  `ProfileUpdateRequest`:7, `PasswordChangeRequest`:8, `WithdrawalImpact`:9, `WithdrawalConsequence`:10, `fetchProfile`:27, `updateProfile`:32, `changePassword`:37, `resendVerificationEmail`:45, `fetchWithdrawalImpact`:49, `grantConsent`:54, `withdrawConsent`:59, `fetchActiveSessions`:68 (+3 more)

#### `frontend/src/features/profile/components/`

- **[AccountDetailsForm.tsx](../frontend/src/features/profile/components/AccountDetailsForm.tsx)** - UC-03 A3: name and email. Only changed fields are sent, and a new email  
  `AccountDetailsForm`:31
- **[ConsentSection.tsx](../frontend/src/features/profile/components/ConsentSection.tsx)** - UC-03 A1.3 and A2.3: grant or withdraw consent to process financial  
  `WITHDRAWAL_IMPACT_QUERY_KEY`:18, `ConsentSection`:40
- **[DevicesSection.tsx](../frontend/src/features/profile/components/DevicesSection.tsx)** - Signed-in devices: how many browsers hold a session for this account, and a  
  `DevicesSection`:19
- **[PasswordChangeForm.tsx](../frontend/src/features/profile/components/PasswordChangeForm.tsx)** - UC-03 A3.3: change the password while signed in. Other devices are signed  
  `PasswordChangeForm`:19
- **[VerificationNotice.tsx](../frontend/src/features/profile/components/VerificationNotice.tsx)** - UC-02 A3.3: an unconfirmed account is told what it cannot do yet and can ask  
  `VerificationNotice`:9
- **[YourDataSection.tsx](../frontend/src/features/profile/components/YourDataSection.tsx)** - Your data: take a copy of everything FinBot holds, or delete the account for  
  `YourDataSection`:125

#### `frontend/src/features/profile/`

- **[formSchemas.ts](../frontend/src/features/profile/formSchemas.ts)** - Client-side checks for the profile forms; the server re-checks every rule.  
  `accountDetailsSchema`:14, `passwordChangeSchema`:31, `AccountDetailsValues`:39, `PasswordChangeValues`:40

#### `frontend/src/features/profile/pages/`

- **[ProfilePage.tsx](../frontend/src/features/profile/pages/ProfilePage.tsx)** - UC-03 Manage Profile and Consent: the signed-in user's own account. Who you  
  `ProfilePage`:202

#### `frontend/src/features/reconciliation/api/`

- **[importsApi.ts](../frontend/src/features/reconciliation/api/importsApi.ts)** - UC-07 calls. The upload sends the file itself as the request body (not a  
  `TransactionImport`:7, `ImportPreview`:8, `ColumnMapping`:9, `ImportStatus`:10, `RecordField`:11, `DateFormat`:12, `IMPORTS_QUERY_KEY`:14, `importQueryKey`:15, `previewQueryKey`:16, `WORKING_STATUSES`:20, `XLSX_TYPE`:21, `recordFileType`:32 (+6 more)
- **[reconciliationApi.ts](../frontend/src/features/reconciliation/api/reconciliationApi.ts)** - UC-08 and UC-09 calls. Runs are worked in the background: the client polls  
  `Run`:7, `RunReport`:8, `Finding`:9, `FindingDetail`:10, `Thresholds`:11, `RunStatus`:12, `FindingType`:13, `Severity`:14, `MatchMethod`:15, `ResolutionStatus`:16, `PairedMonth`:17, `RecordView`:18 (+18 more)

#### `frontend/src/features/reconciliation/components/`

- **[FindingDecision.tsx](../frontend/src/features/reconciliation/components/FindingDecision.tsx)** - UC-09 steps 4-8: resolve by correcting the record, accept with a reason, or  
  `FindingDecision`:92
- **[ImportList.tsx](../frontend/src/features/reconciliation/components/ImportList.tsx)**  
  `ImportList`:9
- **[ImportOutcome.tsx](../frontend/src/features/reconciliation/components/ImportOutcome.tsx)** - UC-07 steps 5-7, E4.6 and A2.7: progress while the rows are stored, then how  
  `ImportOutcome`:80
- **[ImportUploadForm.tsx](../frontend/src/features/reconciliation/components/ImportUploadForm.tsx)** - UC-07 step 1: choose a CSV, XLSX or JSON file. The size and type are checked here  
  `describeUploadError`:32, `ImportUploadForm`:46
- **[MappingForm.tsx](../frontend/src/features/reconciliation/components/MappingForm.tsx)** - UC-07 steps 2-4 and E2.4: the first rows beside the proposed mapping. The  
  `mappingProblem`:28, `MappingForm`:39
- **[ReportSections.tsx](../frontend/src/features/reconciliation/components/ReportSections.tsx)** - The parts of a run's report: the findings to review, most severe first  
  `FindingList`:17, `PairedMonths`:40
- **[RunRequestForm.tsx](../frontend/src/features/reconciliation/components/RunRequestForm.tsx)** - UC-08 step 3 and FR-REC-01: choose the documents and record sets to compare.  
  `RunRequestForm`:31
- **[ThresholdsFields.tsx](../frontend/src/features/reconciliation/components/ThresholdsFields.tsx)** - A2.11: the thresholds a run decides with. They are stored with the run, so  
  `ThresholdsFields`:25

#### `frontend/src/features/reconciliation/pages/`

- **[FindingPage.tsx](../frontend/src/features/reconciliation/pages/FindingPage.tsx)** - UC-09 steps 2-3 and E1.3: one finding with the document and the records  
  `FindingPage`:142
- **[ImportPage.tsx](../frontend/src/features/reconciliation/pages/ImportPage.tsx)** - UC-07 after the upload: confirm the columns, then follow the import.  
  `ImportPage`:13
- **[ImportsPage.tsx](../frontend/src/features/reconciliation/pages/ImportsPage.tsx)** - UC-07: import a record file and see every import's state.  
  `POLL_INTERVAL_MS`:11, `ImportsPage`:13
- **[ReconciliationPage.tsx](../frontend/src/features/reconciliation/pages/ReconciliationPage.tsx)** - UC-08: start a reconciliation and see past runs.  
  `ReconciliationPage`:44
- **[RunReportPage.tsx](../frontend/src/features/reconciliation/pages/RunReportPage.tsx)** - UC-08 steps 10-11, A1.8, A2.11 and E2.6: follow a run until its report is  
  `RunReportPage`:110

#### `frontend/src/features/reconciliation/`

- **[reconciliationWording.ts](../frontend/src/features/reconciliation/reconciliationWording.ts)** - User-facing wording for imports, runs and findings. The server sends stable  
  `IMPORT_STATUS_TEXT`:13, `RECORD_FIELD_TEXT`:22, `REQUIRED_FIELDS`:31, `OPTIONAL_FIELDS`:32, `DATE_FORMATS`:33, `ROW_REASON_TEXT`:40, `FILE_REASON_TEXT`:49, `RUN_STATUS_TEXT`:65, `RUN_FAILURE_TEXT`:72, `FINDING_TYPE_TEXT`:79, `SEVERITY_TEXT`:87, `METHOD_TEXT`:93 (+7 more)

#### `frontend/src/features/tax/api/`

- **[taxApi.ts](../frontend/src/features/tax/api/taxApi.ts)** - UC-10 and UC-11 calls. Questions and calculations are worked in the background:  
  `Question`:7, `QuestionSummary`:8, `Evidence`:9, `QueryOutcome`:10, `EffectiveDateSource`:11, `RetrievalMode`:12, `CalculationType`:13, `CalculationInput`:14, `Calculation`:15, `CalculationSummary`:16, `CalculationOutcome`:17, `RunStatus`:18 (+27 more)

#### `frontend/src/features/tax/chat/`

- **[Attachments.tsx](../frontend/src/features/tax/chat/Attachments.tsx)** - Files added with + wait in the composer, like attachments in Claude or Gemini:  
  `Attachment`:9, `badgeOf`:23, `AttachmentTray`:46
- **[CalculationCard.tsx](../frontend/src/features/tax/chat/CalculationCard.tsx)** - A tax calculation started from the chat (UC-11): followed until it completes,  
  `CalculationCard`:14
- **[ChatMessages.tsx](../frontend/src/features/tax/chat/ChatMessages.tsx)** - One turn of the conversation: the user's question, then FinBot's reply.  
  `STAGES`:35, `UserMessage`:69, `AssistantMessage`:328
- **[ChatPage.tsx](../frontend/src/features/tax/chat/ChatPage.tsx)** - The conversation (UC-10, follow-ups A3.8). A new chat opens on a greeting and  
  `ChatActions`:46, `ChatPageProps`:57, `ChatPage`:121
- **[Composer.tsx](../frontend/src/features/tax/chat/Composer.tsx)** - The message box, after the Gemini and Claude composers: a + menu for adding  
  `ChatMode`:26, `TaxYearChoice`:56, `TAX_YEARS`:58, `Composer`:84, `PlusTrigger`:223
- **[ConversationList.tsx](../frontend/src/features/tax/chat/ConversationList.tsx)** - The sidebar's history: a search box, pinned chats first, then the rest by date,  
  `ConversationList`:216
- **[conversations.ts](../frontend/src/features/tax/chat/conversations.ts)** - The user's conversations, most recently active first: each titled by the  
  `ConversationSummary`:12, `ConversationGroup`:18, `summarise`:26, `groupByDate`:37, `useConversations`:63
- **[income.ts](../frontend/src/features/tax/chat/income.ts)** - Calculate mode reads the income from what was typed, the way people say it in  
  `Income`:22, `readIncome`:36, `currentTaxYear`:51
- **[ItemActions.tsx](../frontend/src/features/tax/chat/ItemActions.tsx)** - The "…" menu on a document, import, run or calculation shown in a chat:  
  `ItemActions`:13
- **[language.ts](../frontend/src/features/tax/chat/language.ts)** - Urdu script (the Arabic blocks) reads right to left; Roman Urdu and English do not.  
  `isUrduScript`:4
- **[polling.ts](../frontend/src/features/tax/chat/polling.ts)** - How often the chat checks on work the server is still doing.  
  `POLL_INTERVAL_MS`:2

#### `frontend/src/features/tax/components/`

- **[EvidenceList.tsx](../frontend/src/features/tax/components/EvidenceList.tsx)** - The provisions an answer cites, or the law FinBot found when it could not answer.  
  `EvidenceList`:10, `Disclaimer`:28
- **[QuestionCard.tsx](../frontend/src/features/tax/components/QuestionCard.tsx)** - UC-10 step 8 for one question: the verified answer with its citations, confidence  
  `QuestionCard`:73

#### `frontend/src/features/tax/pages/`

- **[AskPage.tsx](../frontend/src/features/tax/pages/AskPage.tsx)** - UC-10: ask a tax question in English, Urdu or Roman Urdu, and follow up in the  
  `POLL_INTERVAL_MS`:23, `TAX_YEARS`:24, `AskPage`:62
- **[CalculatePage.tsx](../frontend/src/features/tax/pages/CalculatePage.tsx)** - UC-11 steps 1-6, A1.5, A2.10 and E2.6: choose the tax year, confirm the inputs -  
  `CalculatePage`:162
- **[CalculationPage.tsx](../frontend/src/features/tax/pages/CalculationPage.tsx)** - UC-11 step 10, A2.10 and E1.3: follow a calculation until it completes, then show  
  `CalculationPage`:111

#### `frontend/src/features/tax/`

- **[taxWording.ts](../frontend/src/features/tax/taxWording.ts)** - User-facing wording for tax questions and calculations. The server sends stable  
  `WORKING_TEXT`:12, `OUTCOME_TEXT`:19, `DATE_SOURCE_TEXT`:29, `DEGRADED_TEXT`:37, `QUESTION_EXPLAINED`:44, `CASE_REASON_TEXT`:54, `ESCALATION_TEXT`:69, `FAILURE_TEXT`:72, `CALCULATION_OUTCOME_TEXT`:79, `UNEXPLAINED_TEXT`:85, `FIELD_REASON_TEXT`:88, `percent`:97

#### `frontend/src/`

- **[main.tsx](../frontend/src/main.tsx)**

#### `frontend/src/routes/`

- **[AdminLayout.tsx](../frontend/src/routes/AdminLayout.tsx)** - The admin dashboard's own frame, apart from the chat: a dark navigation rail  
  `AdminLayout`:78
- **[AppLayout.tsx](../frontend/src/routes/AppLayout.tsx)** - Frame for every page: restores the session once per load (from the httpOnly  
  `AppLayout`:26

#### `frontend/src/routes/chat/`

- **[ItemCards.tsx](../frontend/src/routes/chat/ItemCards.tsx)** - Documents, bank-record imports and reconciliation runs, as the chat shows  
  `ItemCard`:219

#### `frontend/src/routes/`

- **[ChatRoute.tsx](../frontend/src/routes/ChatRoute.tsx)** - The chat, composed with the work other features own. The composer's + menu  
  `ChatRoute`:183
- **[ChatShell.tsx](../frontend/src/routes/ChatShell.tsx)** - The signed-in frame, after the Claude and Gemini web apps: a sidebar with a  
  `ChatShell`:42
- **[ErrorPage.tsx](../frontend/src/routes/ErrorPage.tsx)** - What a visitor sees on an address that does not exist, or if a page fails  
  `NotFoundPage`:46, `ErrorPage`:57
- **[HomeRoute.tsx](../frontend/src/routes/HomeRoute.tsx)** - "/": the chat for a signed-in user; for a visitor, the landing page. The chat  
  `HomeRoute`:13
- **[LandingPage.tsx](../frontend/src/routes/LandingPage.tsx)** - FinBot's landing page, written for anyone who pays tax in Pakistan - not  
  `LandingPage`:326
- **[LegalPage.tsx](../frontend/src/routes/LegalPage.tsx)** - The privacy policy and terms of use, in plain language. They describe what  
  `PrivacyPage`:192, `TermsPage`:196
- **[RequireAdmin.tsx](../frontend/src/routes/RequireAdmin.tsx)** - The admin dashboard is shown only to Platform Admins. Anyone else sees the  
  `RequireAdmin`:9
- **[RequireMember.tsx](../frontend/src/routes/RequireMember.tsx)** - The chat and the user's own pages are for members. An administrator signs in  
  `RequireMember`:7
- **[RequireSession.tsx](../frontend/src/routes/RequireSession.tsx)** - Guards pages that need a signed-in user. The original destination travels  
  `RequireSession`:7
- **[router.tsx](../frontend/src/routes/router.tsx)**  
  `routes`:45, `router`:234
- **[SignedInHome.tsx](../frontend/src/routes/SignedInHome.tsx)** - The signed-in home: a new chat in the chat shell. Its own chunk (HomeRoute).  
  `SignedInHome`:5
- **[StatusPage.tsx](../frontend/src/routes/StatusPage.tsx)** - "/status": whether FinBot's services are up, as most products publish.  
  `StatusPage`:9

#### `frontend/src/shared/components/`

- **[Aurora.tsx](../frontend/src/shared/components/Aurora.tsx)** - The living background: soft colour fields drifting behind a dot grid, a slow  
  `Aurora`:16
- **[BackButton.tsx](../frontend/src/shared/components/BackButton.tsx)** - The back button: a plain arrow in a quiet 32 px square (its background shows only on  
  `BackButton`:9
- **[ChatCard.tsx](../frontend/src/shared/components/ChatCard.tsx)** - Work shown in the chat - a document being read, records imported, a  
  `ChatCardTone`:8, `ChatCard`:27
- **[Dropdown.tsx](../frontend/src/shared/components/Dropdown.tsx)** - A small popover menu, as in the Gemini and Claude composers: a trigger, and a  
  `DropdownOption`:7, `Dropdown`:28
- **[FormAlert.tsx](../frontend/src/shared/components/FormAlert.tsx)** - The outcome of an action: an error read out immediately, or a confirmation  
  `FormAlert`:12
- **[HumanCheck.tsx](../frontend/src/shared/components/HumanCheck.tsx)** - Google reCAPTCHA v2, the "I'm not a robot" box, on sign-up and sign-in.  
  `RECAPTCHA_SITE_KEY`:29, `HUMAN_CHECK_ON`:31, `NEED_HUMAN`:33, `HumanCheckHandle`:59, `HumanCheck`:64
- **[Loading.tsx](../frontend/src/shared/components/Loading.tsx)** - FinBot's loading states, one look everywhere:  
  `PageLoader`:10, `Loading`:29, `RouteProgress`:39
- **[Logo.tsx](../frontend/src/shared/components/Logo.tsx)** - FinBot's logo: the "Fb" monogram, two blocky navy letters whose cut-outs  
  `BRAND_NAVY`:15, `Monogram`:25, `LogoMark`:46, `Logo`:69
- **[SubmitButton.tsx](../frontend/src/shared/components/SubmitButton.tsx)**  
  `SubmitButton`:13
- **[SystemStatus.tsx](../frontend/src/shared/components/SystemStatus.tsx)** - Shows whether the backend and each store it depends on are reachable.  
  `SystemStatus`:6
- **[TextField.tsx](../frontend/src/shared/components/TextField.tsx)** - A labelled input wired for accessibility: the error is announced and linked  
  `TextField`:15

#### `frontend/src/shared/hooks/`

- **[useReadiness.ts](../frontend/src/shared/hooks/useReadiness.ts)**  
  `READINESS_QUERY_KEY`:5, `useReadiness`:9
- **[useTheme.ts](../frontend/src/shared/hooks/useTheme.ts)** - Light or dark: the user's choice if they made one, otherwise the system's.  
  `Theme`:6, `DARK_MODE_ENABLED`:9, `applyInitialTheme`:27, `useTheme`:31

#### `frontend/src/shared/lib/`

- **[apiClient.ts](../frontend/src/shared/lib/apiClient.ts)** - The HTTP client every feature uses. It attaches the in-memory access token  
  `apiClient`:19, `LivenessResponse`:46, `ReadinessResponse`:47
- **[fieldSchemas.ts](../frontend/src/shared/lib/fieldSchemas.ts)** - Field rules shared by every form that takes an email or a new password. They  
  `MIN_PASSWORD_LENGTH`:5, `newPasswordField`:9, `NAME_DIGITS`:17, `NAME_SYMBOLS`:18, `NAME_TOO_SHORT`:20, `fullNameProblem`:23, `fullNameField`:34, `emailField`:44, `PASSWORDS_DIFFER`:47
- **[forms.ts](../frontend/src/shared/lib/forms.ts)** - Form plumbing shared by every page: submitting through React Hook Form, and  
  `applyFieldProblems`:11, `hasFieldErrors`:28, `onSubmitOf`:36
- **[healthApi.ts](../frontend/src/shared/lib/healthApi.ts)** - Health endpoints. Readiness answers 503 with a full body when a store is down,  
  `fetchReadiness`:7
- **[http.ts](../frontend/src/shared/lib/http.ts)** - HTTP primitives shared by every API module: the axios factory and the  
  `API_BASE_URL`:7, `CORRELATION_ID_HEADER`:9, `FieldProblem`:14, `ApiProblem`:23, `ApiError`:39, `toApiError`:74, `hasProblemCode`:95, `createHttpClient`:107
- **[linkToken.ts](../frontend/src/shared/lib/linkToken.ts)** - Emailed links carry their token in the URL fragment (``#token=...``), which  
  `readLinkToken`:5
- **[money.ts](../frontend/src/shared/lib/money.ts)** - Rupee amounts as the API sends them: decimal strings, never floats.  
  `formatMoney`:5
- **[problemMessages.ts](../frontend/src/shared/lib/problemMessages.ts)** - User-facing wording for the backend's stable error and reason codes. The  
  `UserFacingError`:81, `describeError`:85, `describeFieldProblem`:105
- **[queryKeys.ts](../frontend/src/shared/lib/queryKeys.ts)** - Query keys used by more than one feature. A feature that changes the account  
  `PROFILE_QUERY_KEY`:5

#### `frontend/src/shared/panel/`

- **[SidePanel.tsx](../frontend/src/shared/panel/SidePanel.tsx)** - The panel beside the conversation (like a canvas): any feature can open its  
  `SidePanelProvider`:28, `useSidePanel`:38, `SidePanel`:48

#### `frontend/src/shared/password/`

- **[PasswordStrength.tsx](../frontend/src/shared/password/PasswordStrength.tsx)** - A live strength meter and checklist for a new password, using zxcvbn - the  
  `PasswordStrength`:96

#### `frontend/src/shared/session/`

- **[sessionApi.ts](../frontend/src/shared/session/sessionApi.ts)** - Starting, renewing and ending sessions (UC-02). These calls use a bare HTTP  
  `Credentials`:12, `logIn`:20, `refreshSession`:37, `logOut`:60
- **[sessionStore.ts](../frontend/src/shared/session/sessionStore.ts)** - The signed-in session, held in memory only. The access token is never put in  
  `Account`:7, `SessionResponse`:8, `SessionState`:10, `sessionStore`:29
- **[useSession.ts](../frontend/src/shared/session/useSession.ts)**  
  `RESTORE_SESSION_QUERY_KEY`:7, `useSession`:10, `useRestoreSession`:19

#### `frontend/src/test/`

- **[documentFixtures.ts](../frontend/src/test/documentFixtures.ts)** - Server-shaped document bodies for MSW handlers.  
  `DOCUMENT_ID`:8, `aDocument`:10, `aField`:24, `aDetail`:38
- **[reconciliationFixtures.ts](../frontend/src/test/reconciliationFixtures.ts)** - Server-shaped import, run and finding bodies for MSW handlers.  
  `IMPORT_ID`:6, `RUN_ID`:7, `FINDING_ID`:8, `RECORD_ID`:9, `COPY_ID`:10, `DOCUMENT_ID`:11, `anImport`:16, `aPreview`:44, `aRun`:66, `aFinding`:87, `aRecord`:116, `aReport`:131 (+1 more)
- **[renderWithProviders.tsx](../frontend/src/test/renderWithProviders.tsx)**  
  `renderAtRoute`:13
- **[renderWithQueryClient.tsx](../frontend/src/test/renderWithQueryClient.tsx)**  
  `renderWithQueryClient`:6
- **[sessionFixtures.ts](../frontend/src/test/sessionFixtures.ts)** - Server-shaped account and session bodies for MSW handlers and session setup.  
  `anAccount`:5, `aSession`:18, `signIn`:31
- **[setup.ts](../frontend/src/test/setup.ts)** - Vitest setup: DOM matchers and a Mock Service Worker server, so component  
  `server`:10
- **[taxFixtures.ts](../frontend/src/test/taxFixtures.ts)** - Server-shaped question and calculation bodies for MSW handlers.  
  `QUERY_ID`:6, `CONVERSATION_ID`:7, `CALCULATION_ID`:8, `DISCLAIMER`:9, `anEvidence`:12, `aQuestion`:24, `aCalculationType`:53, `aCalculation`:88
