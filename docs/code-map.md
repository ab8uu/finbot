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
| Sign-up endpoint | [backend/src/finbot/api/routers/auth_router.py:45](../backend/src/finbot/api/routers/auth_router.py#L45) |
| Sign-up logic | [backend/src/finbot/application/registration_service.py:61](../backend/src/finbot/application/registration_service.py#L61) |
| Sign-in endpoint | [backend/src/finbot/api/routers/auth_router.py:85](../backend/src/finbot/api/routers/auth_router.py#L85) |
| Sign-in logic and lockout | [backend/src/finbot/application/authentication_service.py:40](../backend/src/finbot/application/authentication_service.py#L40) |
| reCAPTCHA check (server) | [backend/src/finbot/security/recaptcha.py:13](../backend/src/finbot/security/recaptcha.py#L13) |
| reCAPTCHA box (browser) | [frontend/src/shared/components/HumanCheck.tsx:59](../frontend/src/shared/components/HumanCheck.tsx#L59) |
| Password rules | [backend/src/finbot/domain/password_policy.py:46](../backend/src/finbot/domain/password_policy.py#L46) |
| Password guessability + breach check | [backend/src/finbot/security/password_screen.py:21](../backend/src/finbot/security/password_screen.py#L21) |
| Password strength meter (browser) | [frontend/src/shared/password/PasswordStrength.tsx:86](../frontend/src/shared/password/PasswordStrength.tsx#L86) |
| Full-name rules | [backend/src/finbot/domain/name_policy.py:27](../backend/src/finbot/domain/name_policy.py#L27) |
| Full-name rules (browser) | [frontend/src/shared/lib/fieldSchemas.ts:20](../frontend/src/shared/lib/fieldSchemas.ts#L20) |
| Email confirmation | [backend/src/finbot/application/registration_service.py:83](../backend/src/finbot/application/registration_service.py#L83) |
| Password reset | [backend/src/finbot/application/password_reset_service.py:19](../backend/src/finbot/application/password_reset_service.py#L19) |
| Profile changes | [backend/src/finbot/application/profile_service.py:62](../backend/src/finbot/application/profile_service.py#L62) |
| Consent give / withdraw | [backend/src/finbot/application/consent_service.py:34](../backend/src/finbot/application/consent_service.py#L34) |
| Sign-in page | [frontend/src/features/auth/pages/LoginPage.tsx:35](../frontend/src/features/auth/pages/LoginPage.tsx#L35) |
| Sign-up page | [frontend/src/features/auth/pages/RegisterPage.tsx:36](../frontend/src/features/auth/pages/RegisterPage.tsx#L36) |
| Profile page | [frontend/src/features/profile/pages/ProfilePage.tsx:198](../frontend/src/features/profile/pages/ProfilePage.tsx#L198) |

### Chat

| Feature | Where |
|---|---|
| Chat page (messages, send, attachments) | [frontend/src/features/tax/chat/ChatPage.tsx:103](../frontend/src/features/tax/chat/ChatPage.tsx#L103) |
| Message box (composer) | [frontend/src/features/tax/chat/Composer.tsx:19](../frontend/src/features/tax/chat/Composer.tsx#L19) |
| Attachment cards in the composer | [frontend/src/features/tax/chat/Attachments.tsx:36](../frontend/src/features/tax/chat/Attachments.tsx#L36) |
| Item menu: remove / delete | [frontend/src/features/tax/chat/ItemActions.tsx:9](../frontend/src/features/tax/chat/ItemActions.tsx#L9) |
| + menu (upload choices) | [frontend/src/routes/ChatRoute.tsx:68](../frontend/src/routes/ChatRoute.tsx#L68) |
| Sidebar: chat list, rename, pin, delete | [frontend/src/features/tax/chat/ConversationList.tsx:213](../frontend/src/features/tax/chat/ConversationList.tsx#L213) |
| Answer bubble and citations | [frontend/src/features/tax/chat/ChatMessages.tsx:276](../frontend/src/features/tax/chat/ChatMessages.tsx#L276) |
| Chats (start, rename, link, unlink) | [backend/src/finbot/application/conversation_service.py:32](../backend/src/finbot/application/conversation_service.py#L32) |

### Questions

| Feature | Where |
|---|---|
| Ask a question (queue it) | [backend/src/finbot/application/tax_question_service.py:58](../backend/src/finbot/application/tax_question_service.py#L58) |
| Question pipeline (graph) | [backend/src/finbot/orchestration/reasoning_graph.py:52](../backend/src/finbot/orchestration/reasoning_graph.py#L52) |
| Hello / small-talk replies | [backend/src/finbot/services/reasoning/general_replier.py:33](../backend/src/finbot/services/reasoning/general_replier.py#L33) |
| Urdu / Roman Urdu translation | [backend/src/finbot/services/reasoning/question_translator.py:17](../backend/src/finbot/services/reasoning/question_translator.py#L17) |
| Law retrieval (Qdrant + Neo4j) | [backend/src/finbot/services/retrieval/retriever.py:59](../backend/src/finbot/services/retrieval/retriever.py#L59) |
| Answer drafting (Claude) | [backend/src/finbot/services/reasoning/explanation_drafter.py:108](../backend/src/finbot/services/reasoning/explanation_drafter.py#L108) |
| Fact-checking each claim | [backend/src/finbot/services/verification/verification_service.py:68](../backend/src/finbot/services/verification/verification_service.py#L68) |
| Claude API client | [backend/src/finbot/infrastructure/llm/anthropic_llm_service.py:24](../backend/src/finbot/infrastructure/llm/anthropic_llm_service.py#L24) |
| Spending budget for Claude | [backend/src/finbot/infrastructure/llm/budgeted_llm_service.py:23](../backend/src/finbot/infrastructure/llm/budgeted_llm_service.py#L23) |

### Calculation

| Feature | Where |
|---|---|
| Request a calculation | [backend/src/finbot/application/tax_calculation_service.py:102](../backend/src/finbot/application/tax_calculation_service.py#L102) |
| Tax rules by year (registry) | [backend/src/finbot/services/reasoning/rule_registry.py:42](../backend/src/finbot/services/reasoning/rule_registry.py#L42) |
| Salary tax rule, TY2026 | [backend/src/finbot/services/reasoning/rules/salary_tax_ty2026_v1.py:8](../backend/src/finbot/services/reasoning/rules/salary_tax_ty2026_v1.py#L8) |
| Calculation card in chat | [frontend/src/features/tax/chat/CalculationCard.tsx:11](../frontend/src/features/tax/chat/CalculationCard.tsx#L11) |

### Documents

| Feature | Where |
|---|---|
| Upload endpoint | [backend/src/finbot/api/routers/document_router.py:60](../backend/src/finbot/api/routers/document_router.py#L60) |
| Upload checks and encrypted storage | [backend/src/finbot/application/document_service.py:54](../backend/src/finbot/application/document_service.py#L54) |
| Ingestion pipeline (graph) | [backend/src/finbot/orchestration/ingestion_graph.py:39](../backend/src/finbot/orchestration/ingestion_graph.py#L39) |
| OCR | [backend/src/finbot/services/document_intelligence/ocr_engine.py:42](../backend/src/finbot/services/document_intelligence/ocr_engine.py#L42) |
| Masking ID numbers and names | [backend/src/finbot/services/document_intelligence/pii_masker.py:51](../backend/src/finbot/services/document_intelligence/pii_masker.py#L51) |
| Field extraction | [backend/src/finbot/services/document_intelligence/field_extractor.py:83](../backend/src/finbot/services/document_intelligence/field_extractor.py#L83) |
| Document kinds and their fields | [backend/src/finbot/domain/document_kinds.py:91](../backend/src/finbot/domain/document_kinds.py#L91) |
| Review and confirm values | [backend/src/finbot/application/document_review_service.py:44](../backend/src/finbot/application/document_review_service.py#L44) |
| Document review page | [frontend/src/features/documents/pages/DocumentReviewPage.tsx:26](../frontend/src/features/documents/pages/DocumentReviewPage.tsx#L26) |

### Reconciliation

| Feature | Where |
|---|---|
| Bank-record import | [backend/src/finbot/application/transaction_import_service.py:60](../backend/src/finbot/application/transaction_import_service.py#L60) |
| Column mapping | [backend/src/finbot/services/reconciliation/column_mapper.py:41](../backend/src/finbot/services/reconciliation/column_mapper.py#L41) |
| Run a reconciliation | [backend/src/finbot/application/reconciliation_service.py:33](../backend/src/finbot/application/reconciliation_service.py#L33) |
| Reconciliation pipeline (graph) | [backend/src/finbot/orchestration/reconciliation_graph.py:20](../backend/src/finbot/orchestration/reconciliation_graph.py#L20) |
| Fuzzy name matching | [backend/src/finbot/services/reconciliation/fuzzy_matcher.py:10](../backend/src/finbot/services/reconciliation/fuzzy_matcher.py#L10) |
| Finding classes (missing, duplicate...) | [backend/src/finbot/services/reconciliation/discrepancy_classifier.py:26](../backend/src/finbot/services/reconciliation/discrepancy_classifier.py#L26) |
| Accept / resolve / escalate a finding | [backend/src/finbot/application/finding_service.py:33](../backend/src/finbot/application/finding_service.py#L33) |

### Admin

| Feature | Where |
|---|---|
| Admin service (all controls) | [backend/src/finbot/application/admin_service.py:60](../backend/src/finbot/application/admin_service.py#L60) |
| Admin endpoints | [backend/src/finbot/api/routers/admin_router.py:25](../backend/src/finbot/api/routers/admin_router.py#L25) |
| Counts, user list, filters (SQL) | [backend/src/finbot/infrastructure/database/admin_queries.py:42](../backend/src/finbot/infrastructure/database/admin_queries.py#L42) |
| Overview tile detail pages (SQL) | [backend/src/finbot/infrastructure/database/admin_insights.py:35](../backend/src/finbot/infrastructure/database/admin_insights.py#L35) |
| Dashboard pages (all sections) | [frontend/src/features/admin/pages/AdminSections.tsx:269](../frontend/src/features/admin/pages/AdminSections.tsx#L269) |
| Users page with filters | [frontend/src/features/admin/pages/AdminSections.tsx:489](../frontend/src/features/admin/pages/AdminSections.tsx#L489) |
| Tile detail page | [frontend/src/features/admin/pages/AdminSections.tsx:909](../frontend/src/features/admin/pages/AdminSections.tsx#L909) |
| Admin frame and sidebar | [frontend/src/routes/AdminLayout.tsx:74](../frontend/src/routes/AdminLayout.tsx#L74) |
| Create the admin account | [backend/scripts/create_admin.py:74](../backend/scripts/create_admin.py#L74) |

### Website

| Feature | Where |
|---|---|
| All routes (URL -> page) | [frontend/src/routes/router.tsx:39](../frontend/src/routes/router.tsx#L39) |
| Landing page | [frontend/src/routes/LandingPage.tsx:311](../frontend/src/routes/LandingPage.tsx#L311) |
| Landing hero: FinBot name and orbit | [frontend/src/routes/LandingPage.tsx:372](../frontend/src/routes/LandingPage.tsx#L372) |
| Scroll-reveal animations | [frontend/src/routes/LandingPage.tsx:213](../frontend/src/routes/LandingPage.tsx#L213) |
| Logo (Fb monogram) | [frontend/src/shared/components/Logo.tsx:16](../frontend/src/shared/components/Logo.tsx#L16) |
| Back button | [frontend/src/shared/components/BackButton.tsx:4](../frontend/src/shared/components/BackButton.tsx#L4) |
| Loading screens | [frontend/src/shared/components/Loading.tsx:6](../frontend/src/shared/components/Loading.tsx#L6) |
| Theme colours and animations (CSS) | [frontend/src/index.css:14](../frontend/src/index.css#L14) |
| Error messages shown to users | [frontend/src/shared/lib/problemMessages.ts:28](../frontend/src/shared/lib/problemMessages.ts#L28) |
| Privacy policy and terms | [frontend/src/routes/LegalPage.tsx:188](../frontend/src/routes/LegalPage.tsx#L188) |

### Platform

| Feature | Where |
|---|---|
| App assembly (every service wired) | [backend/src/finbot/main.py:320](../backend/src/finbot/main.py#L320) |
| Settings (.env) | [backend/src/finbot/config.py:49](../backend/src/finbot/config.py#L49) |
| Background worker | [backend/src/finbot/jobs/worker.py:128](../backend/src/finbot/jobs/worker.py#L128) |
| Rate limits | [backend/src/finbot/api/dependencies.py:104](../backend/src/finbot/api/dependencies.py#L104) |
| Error responses (problem+json) | [backend/src/finbot/api/errors.py:58](../backend/src/finbot/api/errors.py#L58) |
| Health checks | [backend/src/finbot/api/routers/health_router.py:15](../backend/src/finbot/api/routers/health_router.py#L15) |

## 3. API endpoints

| Method | Path | Handler |
|---|---|---|
| GET | `/api/v1/admin/overview` | [backend/src/finbot/api/routers/admin_router.py:43](../backend/src/finbot/api/routers/admin_router.py#L43) `overview` |
| GET | `/api/v1/admin/insights/{area}` | [backend/src/finbot/api/routers/admin_router.py:48](../backend/src/finbot/api/routers/admin_router.py#L48) `insight` |
| GET | `/api/v1/admin/users` | [backend/src/finbot/api/routers/admin_router.py:57](../backend/src/finbot/api/routers/admin_router.py#L57) `users` |
| POST | `/api/v1/admin/users/{user_id}/suspend` | [backend/src/finbot/api/routers/admin_router.py:76](../backend/src/finbot/api/routers/admin_router.py#L76) `suspend` |
| POST | `/api/v1/admin/users/{user_id}/reinstate` | [backend/src/finbot/api/routers/admin_router.py:81](../backend/src/finbot/api/routers/admin_router.py#L81) `reinstate` |
| POST | `/api/v1/admin/users/{user_id}/unlock` | [backend/src/finbot/api/routers/admin_router.py:86](../backend/src/finbot/api/routers/admin_router.py#L86) `unlock` |
| POST | `/api/v1/admin/users/{user_id}/sign-out` | [backend/src/finbot/api/routers/admin_router.py:91](../backend/src/finbot/api/routers/admin_router.py#L91) `sign_out` |
| PUT | `/api/v1/admin/users/{user_id}/role` | [backend/src/finbot/api/routers/admin_router.py:96](../backend/src/finbot/api/routers/admin_router.py#L96) `set_role` |
| GET | `/api/v1/admin/audit` | [backend/src/finbot/api/routers/admin_router.py:103](../backend/src/finbot/api/routers/admin_router.py#L103) `audit` |
| GET | `/api/v1/admin/escalations` | [backend/src/finbot/api/routers/admin_router.py:115](../backend/src/finbot/api/routers/admin_router.py#L115) `escalations` |
| POST | `/api/v1/auth/registrations` | [backend/src/finbot/api/routers/auth_router.py:45](../backend/src/finbot/api/routers/auth_router.py#L45) `register` |
| POST | `/api/v1/auth/email-verifications` | [backend/src/finbot/api/routers/auth_router.py:62](../backend/src/finbot/api/routers/auth_router.py#L62) `verify_email` |
| POST | `/api/v1/auth/verification-emails` | [backend/src/finbot/api/routers/auth_router.py:74](../backend/src/finbot/api/routers/auth_router.py#L74) `resend_verification_email` |
| POST | `/api/v1/auth/sessions` | [backend/src/finbot/api/routers/auth_router.py:85](../backend/src/finbot/api/routers/auth_router.py#L85) `log_in` |
| POST | `/api/v1/auth/tokens` | [backend/src/finbot/api/routers/auth_router.py:95](../backend/src/finbot/api/routers/auth_router.py#L95) `refresh_session` |
| DELETE | `/api/v1/auth/sessions/current` | [backend/src/finbot/api/routers/auth_router.py:111](../backend/src/finbot/api/routers/auth_router.py#L111) `log_out` |
| POST | `/api/v1/auth/password-resets` | [backend/src/finbot/api/routers/auth_router.py:125](../backend/src/finbot/api/routers/auth_router.py#L125) `request_password_reset` |
| POST | `/api/v1/auth/password-resets/confirmation` | [backend/src/finbot/api/routers/auth_router.py:137](../backend/src/finbot/api/routers/auth_router.py#L137) `confirm_password_reset` |
| POST | `/api/v1/documents` | [backend/src/finbot/api/routers/document_router.py:60](../backend/src/finbot/api/routers/document_router.py#L60) `upload_document` |
| GET | `/api/v1/documents` | [backend/src/finbot/api/routers/document_router.py:75](../backend/src/finbot/api/routers/document_router.py#L75) `list_documents` |
| GET | `/api/v1/documents/{document_id}` | [backend/src/finbot/api/routers/document_router.py:80](../backend/src/finbot/api/routers/document_router.py#L80) `get_document` |
| GET | `/api/v1/documents/{document_id}/pages/{page}` | [backend/src/finbot/api/routers/document_router.py:97](../backend/src/finbot/api/routers/document_router.py#L97) `get_page_image` |
| POST | `/api/v1/documents/{document_id}/field-checks` | [backend/src/finbot/api/routers/document_router.py:111](../backend/src/finbot/api/routers/document_router.py#L111) `check_field` |
| POST | `/api/v1/documents/{document_id}/confirmation` | [backend/src/finbot/api/routers/document_router.py:126](../backend/src/finbot/api/routers/document_router.py#L126) `confirm_document` |
| DELETE | `/api/v1/documents/{document_id}` | [backend/src/finbot/api/routers/document_router.py:139](../backend/src/finbot/api/routers/document_router.py#L139) `discard_document` |
| GET | `/api/v1/health/live` | [backend/src/finbot/api/routers/health_router.py:40](../backend/src/finbot/api/routers/health_router.py#L40) `read_liveness` |
| GET | `/api/v1/health/ready` | [backend/src/finbot/api/routers/health_router.py:49](../backend/src/finbot/api/routers/health_router.py#L49) `read_readiness` |
| GET | `/api/v1/profile` | [backend/src/finbot/api/routers/profile_router.py:42](../backend/src/finbot/api/routers/profile_router.py#L42) `read_profile` |
| PATCH | `/api/v1/profile` | [backend/src/finbot/api/routers/profile_router.py:47](../backend/src/finbot/api/routers/profile_router.py#L47) `update_profile` |
| PUT | `/api/v1/profile/password` | [backend/src/finbot/api/routers/profile_router.py:62](../backend/src/finbot/api/routers/profile_router.py#L62) `change_password` |
| GET | `/api/v1/profile/consent/withdrawal-impact` | [backend/src/finbot/api/routers/profile_router.py:73](../backend/src/finbot/api/routers/profile_router.py#L73) `read_withdrawal_impact` |
| POST | `/api/v1/profile/consent-grants` | [backend/src/finbot/api/routers/profile_router.py:80](../backend/src/finbot/api/routers/profile_router.py#L80) `grant_consent` |
| POST | `/api/v1/profile/consent-withdrawals` | [backend/src/finbot/api/routers/profile_router.py:88](../backend/src/finbot/api/routers/profile_router.py#L88) `withdraw_consent` |
| GET | `/api/v1/profile/sessions` | [backend/src/finbot/api/routers/profile_router.py:98](../backend/src/finbot/api/routers/profile_router.py#L98) `read_sessions` |
| POST | `/api/v1/profile/sessions/sign-out-others` | [backend/src/finbot/api/routers/profile_router.py:103](../backend/src/finbot/api/routers/profile_router.py#L103) `sign_out_other_devices` |
| GET | `/api/v1/profile/export` | [backend/src/finbot/api/routers/profile_router.py:112](../backend/src/finbot/api/routers/profile_router.py#L112) `export_data` |
| POST | `/api/v1/profile/closure` | [backend/src/finbot/api/routers/profile_router.py:150](../backend/src/finbot/api/routers/profile_router.py#L150) `close_account` |
| POST | `/api/v1/reconciliation-runs` | [backend/src/finbot/api/routers/reconciliation_router.py:42](../backend/src/finbot/api/routers/reconciliation_router.py#L42) `request_run` |
| GET | `/api/v1/reconciliation-runs` | [backend/src/finbot/api/routers/reconciliation_router.py:50](../backend/src/finbot/api/routers/reconciliation_router.py#L50) `list_runs` |
| GET | `/api/v1/reconciliation-runs/{run_id}` | [backend/src/finbot/api/routers/reconciliation_router.py:58](../backend/src/finbot/api/routers/reconciliation_router.py#L58) `get_report` |
| POST | `/api/v1/reconciliation-runs/{run_id}/reruns` | [backend/src/finbot/api/routers/reconciliation_router.py:71](../backend/src/finbot/api/routers/reconciliation_router.py#L71) `rerun` |
| GET | `/api/v1/findings/{finding_id}` | [backend/src/finbot/api/routers/reconciliation_router.py:81](../backend/src/finbot/api/routers/reconciliation_router.py#L81) `get_finding` |
| POST | `/api/v1/findings/{finding_id}/acceptance` | [backend/src/finbot/api/routers/reconciliation_router.py:93](../backend/src/finbot/api/routers/reconciliation_router.py#L93) `accept_finding` |
| POST | `/api/v1/findings/{finding_id}/escalation` | [backend/src/finbot/api/routers/reconciliation_router.py:103](../backend/src/finbot/api/routers/reconciliation_router.py#L103) `escalate_finding` |
| POST | `/api/v1/findings/{finding_id}/resolution` | [backend/src/finbot/api/routers/reconciliation_router.py:115](../backend/src/finbot/api/routers/reconciliation_router.py#L115) `resolve_finding` |
| POST | `/api/v1/conversations` | [backend/src/finbot/api/routers/tax_router.py:46](../backend/src/finbot/api/routers/tax_router.py#L46) `start_conversation` |
| GET | `/api/v1/conversations` | [backend/src/finbot/api/routers/tax_router.py:51](../backend/src/finbot/api/routers/tax_router.py#L51) `list_conversations` |
| PATCH | `/api/v1/conversations/{conversation_id}` | [backend/src/finbot/api/routers/tax_router.py:62](../backend/src/finbot/api/routers/tax_router.py#L62) `rename_conversation` |
| DELETE | `/api/v1/conversations/{conversation_id}` | [backend/src/finbot/api/routers/tax_router.py:78](../backend/src/finbot/api/routers/tax_router.py#L78) `delete_conversation` |
| GET | `/api/v1/conversations/{conversation_id}/items` | [backend/src/finbot/api/routers/tax_router.py:89](../backend/src/finbot/api/routers/tax_router.py#L89) `list_conversation_items` |
| POST | `/api/v1/conversations/{conversation_id}/items` | [backend/src/finbot/api/routers/tax_router.py:101](../backend/src/finbot/api/routers/tax_router.py#L101) `link_conversation_item` |
| DELETE | `/api/v1/conversations/{conversation_id}/items/{item_id}` | [backend/src/finbot/api/routers/tax_router.py:119](../backend/src/finbot/api/routers/tax_router.py#L119) `unlink_conversation_item` |
| POST | `/api/v1/tax-questions` | [backend/src/finbot/api/routers/tax_router.py:135](../backend/src/finbot/api/routers/tax_router.py#L135) `ask_question` |
| GET | `/api/v1/tax-questions` | [backend/src/finbot/api/routers/tax_router.py:143](../backend/src/finbot/api/routers/tax_router.py#L143) `list_questions` |
| GET | `/api/v1/tax-questions/{query_id}` | [backend/src/finbot/api/routers/tax_router.py:151](../backend/src/finbot/api/routers/tax_router.py#L151) `get_question` |
| GET | `/api/v1/tax-conversations/{conversation_id}` | [backend/src/finbot/api/routers/tax_router.py:159](../backend/src/finbot/api/routers/tax_router.py#L159) `get_conversation` |
| GET | `/api/v1/tax-calculation-types` | [backend/src/finbot/api/routers/tax_router.py:170](../backend/src/finbot/api/routers/tax_router.py#L170) `list_calculation_types` |
| POST | `/api/v1/tax-calculations` | [backend/src/finbot/api/routers/tax_router.py:184](../backend/src/finbot/api/routers/tax_router.py#L184) `request_calculation` |
| GET | `/api/v1/tax-calculations` | [backend/src/finbot/api/routers/tax_router.py:193](../backend/src/finbot/api/routers/tax_router.py#L193) `list_calculations` |
| GET | `/api/v1/tax-calculations/{calculation_id}` | [backend/src/finbot/api/routers/tax_router.py:203](../backend/src/finbot/api/routers/tax_router.py#L203) `get_calculation` |
| POST | `/api/v1/transaction-imports` | [backend/src/finbot/api/routers/transaction_router.py:53](../backend/src/finbot/api/routers/transaction_router.py#L53) `upload_records` |
| POST | `/api/v1/transaction-imports/from-document/{document_id}` | [backend/src/finbot/api/routers/transaction_router.py:72](../backend/src/finbot/api/routers/transaction_router.py#L72) `import_statement` |
| GET | `/api/v1/transaction-imports` | [backend/src/finbot/api/routers/transaction_router.py:83](../backend/src/finbot/api/routers/transaction_router.py#L83) `list_imports` |
| GET | `/api/v1/transaction-imports/{import_id}` | [backend/src/finbot/api/routers/transaction_router.py:88](../backend/src/finbot/api/routers/transaction_router.py#L88) `get_import` |
| GET | `/api/v1/transaction-imports/{import_id}/preview` | [backend/src/finbot/api/routers/transaction_router.py:98](../backend/src/finbot/api/routers/transaction_router.py#L98) `get_preview` |
| PUT | `/api/v1/transaction-imports/{import_id}/mapping` | [backend/src/finbot/api/routers/transaction_router.py:111](../backend/src/finbot/api/routers/transaction_router.py#L111) `confirm_mapping` |
| GET | `/api/v1/transaction-imports/{import_id}/rejected-rows` | [backend/src/finbot/api/routers/transaction_router.py:126](../backend/src/finbot/api/routers/transaction_router.py#L126) `download_rejected_rows` |

## 4. Website pages

| URL | Defined at | Page |
|---|---|---|
| `/` | [frontend/src/routes/router.tsx:45](../frontend/src/routes/router.tsx#L45) | HomeRoute |
| `/register` | [frontend/src/routes/router.tsx:46](../frontend/src/routes/router.tsx#L46) | RegisterPage |
| `/login` | [frontend/src/routes/router.tsx:47](../frontend/src/routes/router.tsx#L47) | LoginPage |
| `/verify-email` | [frontend/src/routes/router.tsx:49](../frontend/src/routes/router.tsx#L49) | VerifyEmailPage |
| `/forgot-password` | [frontend/src/routes/router.tsx:54](../frontend/src/routes/router.tsx#L54) | ForgotPasswordPage |
| `/reset-password` | [frontend/src/routes/router.tsx:59](../frontend/src/routes/router.tsx#L59) | ResetPasswordPage |
| `/status` | [frontend/src/routes/router.tsx:63](../frontend/src/routes/router.tsx#L63) | StatusPage |
| `/privacy` | [frontend/src/routes/router.tsx:64](../frontend/src/routes/router.tsx#L64) | PrivacyPage |
| `/terms` | [frontend/src/routes/router.tsx:65](../frontend/src/routes/router.tsx#L65) | TermsPage |
| `/admin` | [frontend/src/routes/router.tsx:73](../frontend/src/routes/router.tsx#L73) | AdminLayout |
| `/admin/accounts` | [frontend/src/routes/router.tsx:78](../frontend/src/routes/router.tsx#L78) | AccountsInsight |
| `/admin/questions` | [frontend/src/routes/router.tsx:83](../frontend/src/routes/router.tsx#L83) | QuestionsInsight |
| `/admin/documents` | [frontend/src/routes/router.tsx:88](../frontend/src/routes/router.tsx#L88) | DocumentsInsight |
| `/admin/reconciliations` | [frontend/src/routes/router.tsx:93](../frontend/src/routes/router.tsx#L93) | ReconciliationsInsight |
| `/admin/users` | [frontend/src/routes/router.tsx:97](../frontend/src/routes/router.tsx#L97) | UsersSection |
| `/admin/escalations` | [frontend/src/routes/router.tsx:99](../frontend/src/routes/router.tsx#L99) | EscalationsSection |
| `/admin/activity` | [frontend/src/routes/router.tsx:104](../frontend/src/routes/router.tsx#L104) | ActivitySection |
| `/admin/law` | [frontend/src/routes/router.tsx:108](../frontend/src/routes/router.tsx#L108) | LawSection |
| `/admin/spend` | [frontend/src/routes/router.tsx:110](../frontend/src/routes/router.tsx#L110) | SpendSection |
| `/c/:conversationId` | [frontend/src/routes/router.tsx:125](../frontend/src/routes/router.tsx#L125) | ChatRoute |
| `/profile` | [frontend/src/routes/router.tsx:130](../frontend/src/routes/router.tsx#L130) | ProfilePage |
| `/documents` | [frontend/src/routes/router.tsx:138](../frontend/src/routes/router.tsx#L138) | DocumentsPage |
| `/documents/:documentId` | [frontend/src/routes/router.tsx:146](../frontend/src/routes/router.tsx#L146) | DocumentReviewPage |
| `/transactions` | [frontend/src/routes/router.tsx:154](../frontend/src/routes/router.tsx#L154) | ImportsPage |
| `/transactions/:importId` | [frontend/src/routes/router.tsx:162](../frontend/src/routes/router.tsx#L162) | ImportPage |
| `/reconciliation` | [frontend/src/routes/router.tsx:170](../frontend/src/routes/router.tsx#L170) | ReconciliationPage |
| `/reconciliation/:runId` | [frontend/src/routes/router.tsx:178](../frontend/src/routes/router.tsx#L178) | RunReportPage |
| `/findings/:findingId` | [frontend/src/routes/router.tsx:186](../frontend/src/routes/router.tsx#L186) | FindingPage |
| `/ask` | [frontend/src/routes/router.tsx:194](../frontend/src/routes/router.tsx#L194) | AskPage |
| `/calculate` | [frontend/src/routes/router.tsx:199](../frontend/src/routes/router.tsx#L199) | CalculatePage |
| `/calculations/:calculationId` | [frontend/src/routes/router.tsx:207](../frontend/src/routes/router.tsx#L207) | CalculationPage |
| `(any other address)` | [frontend/src/routes/router.tsx:220](../frontend/src/routes/router.tsx#L220) | NotFoundPage |

## 5. Every source file

Each file with its first line of documentation and its top-level classes,
functions and exports (`name:line`). Tests are left out.

### Backend

#### `backend/src/finbot/api/`

- **[account_services.py](../backend/src/finbot/api/account_services.py)**  
  `RateLimit`:16, `RefreshCookiePolicy`:22, `AccountServices`:28
- **[admin_services.py](../backend/src/finbot/api/admin_services.py)**  
  `AdminServices`:9
- **[correlation_middleware.py](../backend/src/finbot/api/correlation_middleware.py)**  
  `resolve_correlation_id`:26, `CorrelationIdMiddleware`:32, `route_template`:73
- **[dependencies.py](../backend/src/finbot/api/dependencies.py)**  
  `get_health_probes`:34, `get_account_services`:39, `get_document_services`:47, `get_reconciliation_services`:55, `get_tax_services`:63, `get_admin_services`:71, `get_current_user`:79, `get_verified_user`:95, `rate_limited`:104, `upload_rate_limited`:112, `import_rate_limited`:116, `question_rate_limited`:120
- **[document_services.py](../backend/src/finbot/api/document_services.py)**  
  `DocumentServices`:13
- **[errors.py](../backend/src/finbot/api/errors.py)**  
  `FieldError`:41, `ProblemDetail`:49, `problem_responses`:58, `use_problem_media_type`:65, `build_problem_response`:77, `register_exception_handlers`:178, `UnhandledErrorMiddleware`:186
- **[reconciliation_services.py](../backend/src/finbot/api/reconciliation_services.py)**  
  `ReconciliationServices`:15
- **[request_body.py](../backend/src/finbot/api/request_body.py)**  
  `read_limited`:8

#### `backend/src/finbot/api/routers/`

- **[admin_router.py](../backend/src/finbot/api/routers/admin_router.py)**  
  `overview`:43, `insight`:48, `users`:57, `suspend`:76, `reinstate`:81, `unlock`:86, `sign_out`:91, `set_role`:96, `audit`:103, `escalations`:115
- **[auth_router.py](../backend/src/finbot/api/routers/auth_router.py)**  
  `register`:45, `verify_email`:62, `resend_verification_email`:74, `log_in`:85, `refresh_session`:95, `log_out`:111, `request_password_reset`:125, `confirm_password_reset`:137
- **[document_router.py](../backend/src/finbot/api/routers/document_router.py)**  
  `upload_document`:60, `list_documents`:75, `get_document`:80, `get_page_image`:97, `check_field`:111, `confirm_document`:126, `discard_document`:139
- **[health_router.py](../backend/src/finbot/api/routers/health_router.py)**  
  `ReadinessStatus`:18, `LivenessResponse`:23, `DependencyHealthResponse`:27, `ReadinessResponse`:34, `read_liveness`:40, `read_readiness`:49
- **[profile_router.py](../backend/src/finbot/api/routers/profile_router.py)**  
  `read_profile`:42, `update_profile`:47, `change_password`:62, `read_withdrawal_impact`:73, `grant_consent`:80, `withdraw_consent`:88, `read_sessions`:98, `sign_out_other_devices`:103, `export_data`:112, `close_account`:150
- **[reconciliation_router.py](../backend/src/finbot/api/routers/reconciliation_router.py)**  
  `request_run`:42, `list_runs`:50, `get_report`:58, `rerun`:71, `get_finding`:81, `accept_finding`:93, `escalate_finding`:103, `resolve_finding`:115
- **[tax_router.py](../backend/src/finbot/api/routers/tax_router.py)**  
  `start_conversation`:46, `list_conversations`:51, `rename_conversation`:62, `delete_conversation`:78, `list_conversation_items`:89, `link_conversation_item`:101, `unlink_conversation_item`:119, `ask_question`:135, `list_questions`:143, `get_question`:151, `get_conversation`:159, `list_calculation_types`:170 (+3 more)
- **[transaction_router.py](../backend/src/finbot/api/routers/transaction_router.py)**  
  `upload_records`:53, `import_statement`:72, `list_imports`:83, `get_import`:88, `get_preview`:98, `confirm_mapping`:111, `download_rejected_rows`:126

#### `backend/src/finbot/api/schemas/`

- **[accounts.py](../backend/src/finbot/api/schemas/accounts.py)**  
  `RegistrationRequest`:32, `EmailVerificationRequest`:40, `LoginRequest`:44, `PasswordResetRequest`:50, `PasswordResetConfirmation`:54, `ProfileUpdateRequest`:59, `PasswordChangeRequest`:65, `ConsentWithdrawalRequest`:70, `AccountClosureRequest`:74, `ActiveSessionsResponse`:79, `AccountResponse`:83, `SessionResponse`:105 (+1 more)
- **[admin.py](../backend/src/finbot/api/schemas/admin.py)**  
  `CountsResponse`:22, `ActivityResponse`:38, `KnowledgeBaseResponse`:56, `RuleResponse`:65, `SpendResponse`:83, `OverviewResponse`:90, `AdminUserResponse`:138, `UserPageResponse`:170, `UserStateResponse`:175, `SignOutResponse`:191, `RoleRequest`:195, `AuditEntryResponse`:201 (+5 more)
- **[documents.py](../backend/src/finbot/api/schemas/documents.py)**  
  `FieldCheckRequest`:26, `ConfirmationRequest`:31, `IssueResponse`:35, `ShownValueResponse`:44, `SourceRegionResponse`:53, `FieldResponse`:69, `DocumentResponse`:95, `DocumentDetailResponse`:119, `FieldCheckResponse`:130
- **[reconciliation.py](../backend/src/finbot/api/schemas/reconciliation.py)**  
  `ThresholdsBody`:47, `RunRequest`:64, `RerunRequest`:70, `AcceptRequest`:74, `ResolveRequest`:78, `RunResponse`:84, `ComparisonResponse`:122, `FindingResponse`:138, `RecordResponse`:185, `PairedMonthResponse`:207, `RunReportResponse`:229, `CertificateResponse`:245 (+1 more)
- **[tax.py](../backend/src/finbot/api/schemas/tax.py)**  
  `QuestionRequest`:46, `EvidenceResponse`:54, `CalculationOfferResponse`:74, `QuestionSummaryResponse`:79, `QuestionResponse`:99, `CalculationInputResponse`:151, `CalculationTypeResponse`:159, `CalculationRequest`:187, `CalculationStepResponse`:204, `CalculationSummaryResponse`:209, `CalculationResponse`:231, `ConversationResponse`:268 (+4 more)
- **[transactions.py](../backend/src/finbot/api/schemas/transactions.py)**  
  `MappingBody`:27, `RejectedRowResponse`:41, `ImportResponse`:51, `ImportPreviewResponse`:93

#### `backend/src/finbot/api/`

- **[session_cookie.py](../backend/src/finbot/api/session_cookie.py)**  
  `set_refresh_cookie`:11, `clear_refresh_cookie`:23
- **[tax_services.py](../backend/src/finbot/api/tax_services.py)**  
  `TaxServices`:13

#### `backend/src/finbot/application/`

- **[account_closure_service.py](../backend/src/finbot/application/account_closure_service.py)**  
  `AccountClosureService`:26
- **[admin_service.py](../backend/src/finbot/application/admin_service.py)**  
  `RuleStatus`:35, `Spend`:44, `Overview`:52, `AdminService`:60
- **[authentication_service.py](../backend/src/finbot/application/authentication_service.py)**  
  `AuthenticationService`:21
- **[consent_service.py](../backend/src/finbot/application/consent_service.py)**  
  `WithdrawalConsequence`:17, `WithdrawalImpact`:29, `ConsentService`:34
- **[conversation_service.py](../backend/src/finbot/application/conversation_service.py)**  
  `ConversationSummary`:26, `ConversationService`:32
- **[document_consent_participant.py](../backend/src/finbot/application/document_consent_participant.py)**  
  `DocumentConsentParticipant`:16
- **[document_query_service.py](../backend/src/finbot/application/document_query_service.py)**  
  `DocumentQueryService`:20
- **[document_review_service.py](../backend/src/finbot/application/document_review_service.py)**  
  `CheckedValue`:38, `DocumentReviewService`:44
- **[document_service.py](../backend/src/finbot/application/document_service.py)**  
  `UploadCommand`:47, `DocumentService`:54, `owned_document`:138, `destroy_parts`:147
- **[document_views.py](../backend/src/finbot/application/document_views.py)**  
  `ShownValue`:19, `FieldView`:25, `DocumentDetail`:38, `FieldPresenter`:43
- **[email_link_issuer.py](../backend/src/finbot/application/email_link_issuer.py)**  
  `EmailTokenLifetimes`:16, `EmailLinkIssuer`:21
- **[email_links.py](../backend/src/finbot/application/email_links.py)**  
  `EmailLinks`:11
- **[finding_service.py](../backend/src/finbot/application/finding_service.py)**  
  `RecordCorrection`:27, `FindingService`:33, `case_summary`:130
- **[password_reset_service.py](../backend/src/finbot/application/password_reset_service.py)**  
  `PasswordResetService`:19
- **[password_rules.py](../backend/src/finbot/application/password_rules.py)**  
  `password_problems`:7
- **[profile_service.py](../backend/src/finbot/application/profile_service.py)**  
  `ProfileUpdate`:30, `ProfileService`:36
- **[reconciliation_consent_participants.py](../backend/src/finbot/application/reconciliation_consent_participants.py)**  
  `TransactionConsentParticipant`:15, `FindingConsentParticipant`:46
- **[reconciliation_service.py](../backend/src/finbot/application/reconciliation_service.py)**  
  `ReconciliationService`:33, `owned_run`:101
- **[reconciliation_views.py](../backend/src/finbot/application/reconciliation_views.py)**  
  `PairedMonth`:23, `RunReport`:34, `CertificateSide`:41, `FindingDetail`:49, `ReconciliationQueryService`:57, `owned_finding`:98
- **[record_access.py](../backend/src/finbot/application/record_access.py)**  
  `require_consent`:13, `open_records`:19
- **[registration_service.py](../backend/src/finbot/application/registration_service.py)**  
  `RegisterCommand`:34, `RegistrationService`:41
- **[session_issuer.py](../backend/src/finbot/application/session_issuer.py)**  
  `SessionTokens`:14, `issue_session`:22
- **[statement_import_service.py](../backend/src/finbot/application/statement_import_service.py)**  
  `StatementImportService`:22, `statement_csv`:43
- **[tax_calculation_service.py](../backend/src/finbot/application/tax_calculation_service.py)**  
  `Prefill`:46, `CalculationOffer`:52, `SalaryTaxRequest`:59, `CalculationView`:68, `TaxCalculationService`:73
- **[tax_consent_participant.py](../backend/src/finbot/application/tax_consent_participant.py)**  
  `TaxConsentParticipant`:13
- **[tax_question_service.py](../backend/src/finbot/application/tax_question_service.py)**  
  `QueryView`:33, `checked_tax_year`:38, `TaxQuestionService`:44
- **[transaction_import_service.py](../backend/src/finbot/application/transaction_import_service.py)**  
  `ImportUpload`:46, `ImportPreview`:53, `TransactionImportService`:60, `owned_import`:206, `clean_filename`:215

#### `backend/src/finbot/`

- **[config.py](../backend/src/finbot/config.py)**  
  `LlmProvider`:29, `Environment`:36, `LogLevel`:42, `Settings`:49, `production_problems`:169, `DatabaseSettings`:214, `ModelSettings`:222, `KnowledgeBaseSettings`:233, `AdminSeedSettings`:248, `load_settings`:260

#### `backend/src/finbot/domain/`

- **[document_kinds.py](../backend/src/finbot/domain/document_kinds.py)**  
  `TableLayout`:20, `DocumentKind`:40, `kind_of`:376
- **[email_address.py](../backend/src/finbot/domain/email_address.py)**  
  `normalize_email`:4
- **[enums.py](../backend/src/finbot/domain/enums.py)**  
  `UserRole`:6, `EmailTokenPurpose`:15, `AuditAction`:20, `LoginFailureReason`:89, `DocumentType`:96, `DocumentStatus`:103, `RejectionReason`:113, `FieldProtection`:122, `JobType`:128, `JobStatus`:136, `ImportFileFormat`:143, `ImportStatus`:149 (+20 more)
- **[exceptions.py](../backend/src/finbot/domain/exceptions.py)**  
  `FinBotError`:15, `ServiceUnavailableError`:24, `InvalidCredentialsError`:29, `InvalidTokenError`:34, `InvalidEmailLinkError`:39, `EmailNotVerifiedError`:44, `PermissionDeniedError`:49, `RateLimitExceededError`:54, `FieldValidationError`:59, `DuplicateEmailError`:69, `ConfirmationRequiredError`:74, `ConsentRequiredError`:79 (+17 more)
- **[field_values.py](../backend/src/finbot/domain/field_values.py)**  
  `ValueKind`:27, `ValueFormatError`:41, `western_digits`:47, `normalize`:51, `parse_money`:58, `parse_date`:62, `last_four`:66

#### `backend/src/finbot/domain/models/`

- **[audit.py](../backend/src/finbot/domain/models/audit.py)**  
  `AuditEntry`:13, `document_event`:20, `import_event`:31, `run_event`:42, `finding_event`:53, `retrieval_event`:70, `query_event`:81, `calculation_event`:92
- **[credentials.py](../backend/src/finbot/domain/models/credentials.py)**  
  `RefreshSession`:11, `EmailToken`:24
- **[document.py](../backend/src/finbot/domain/models/document.py)**  
  `storage_ref_for`:31, `part_ref`:35, `part_context`:39, `can_move`:43, `FinancialDocument`:48
- **[explanation.py](../backend/src/finbot/domain/models/explanation.py)**  
  `Claim`:13, `Draft`:20, `ClaimCheck`:28, `VerificationOutcome`:36, `evidence_ref`:49, `evidence_listing`:53
- **[extracted_field.py](../backend/src/finbot/domain/models/extracted_field.py)**  
  `PlainValue`:11, `ProtectedIdentifier`:16, `EncryptedText`:22, `SourceRegion`:30, `IssueSeverity`:38, `ValidationIssue`:44, `ExtractedField`:50
- **[job.py](../backend/src/finbot/domain/models/job.py)**  
  `Job`:15
- **[knowledge_base.py](../backend/src/finbot/domain/models/knowledge_base.py)**  
  `Amendment`:14, `Topic`:21, `ProvisionVersion`:29, `Provision`:61, `KnowledgeBaseVersion`:73, `evidence_id_for`:101, `RetrievedEvidence`:106, `EvidenceRecord`:133
- **[reconciliation.py](../backend/src/finbot/domain/models/reconciliation.py)**  
  `Thresholds`:29, `ReconciliationRun`:50, `MatchResult`:105, `FieldComparison`:118, `DiscrepancyFinding`:126
- **[tax.py](../backend/src/finbot/domain/models/tax.py)**  
  `question_context`:28, `checked_question`:32, `TaxQuery`:42, `QueryResult`:121, `CalculationStep`:149, `TaxCalculation`:155, `CalculationResult`:207, `VerificationResult`:224, `Conversation`:238, `ConversationItem`:253
- **[transaction.py](../backend/src/finbot/domain/models/transaction.py)**  
  `import_storage_ref`:43, `import_context`:47, `record_context`:51, `header_signature`:55, `ColumnMapping`:61, `RejectedRow`:82, `TransactionImport`:89, `TransactionRecord`:193
- **[user.py](../backend/src/finbot/domain/models/user.py)**  
  `LockoutPolicy`:14, `User`:20

#### `backend/src/finbot/domain/`

- **[name_policy.py](../backend/src/finbot/domain/name_policy.py)**  
  `NameViolation`:13, `normalize_full_name`:19, `find_name_violations`:27
- **[password_policy.py](../backend/src/finbot/domain/password_policy.py)**  
  `PasswordViolation`:35, `find_password_violations`:46
- **[record_values.py](../backend/src/finbot/domain/record_values.py)**  
  `parse_record_amount`:51, `parse_record_date`:76, `detect_date_format`:99
- **[salary_certificate.py](../backend/src/finbot/domain/salary_certificate.py)**  
  `FieldSpec`:21, `tax_year_periods`:52, `monthly_field`:61, `field_specs`:65, `spec_for`:74, `check_consistency`:82
- **[small_talk.py](../backend/src/finbot/domain/small_talk.py)**  
  `SmallTalk`:14, `small_talk`:211, `small_talk_language`:224, `small_talk_reply`:232
- **[tax_year.py](../backend/src/finbot/domain/tax_year.py)**  
  `InvalidTaxYearError`:14, `pakistan_date`:17, `tax_year_of`:21, `tax_year_start`:25, `tax_year_end`:29, `EffectiveDate`:34, `resolve_effective_date`:43

#### `backend/src/finbot/infrastructure/`

- **[clock.py](../backend/src/finbot/infrastructure/clock.py)**  
  `SystemClock`:6

#### `backend/src/finbot/infrastructure/crypto/`

- **[envelope_cipher.py](../backend/src/finbot/infrastructure/crypto/envelope_cipher.py)**  
  `AesGcmEnvelopeCipher`:17
- **[identifier_digest.py](../backend/src/finbot/infrastructure/crypto/identifier_digest.py)**  
  `HmacIdentifierProtector`:9

#### `backend/src/finbot/infrastructure/database/`

- **[admin_insights.py](../backend/src/finbot/infrastructure/database/admin_insights.py)**  
  `build_insight`:35
- **[admin_queries.py](../backend/src/finbot/infrastructure/database/admin_queries.py)**  
  `SqlAdminQueries`:42
- **[base.py](../backend/src/finbot/infrastructure/database/base.py)**  
  `Base`:17, `CreatedAtMixin`:21, `TimestampsMixin`:27

#### `backend/src/finbot/infrastructure/database/repositories/`

- **[audit_repository.py](../backend/src/finbot/infrastructure/database/repositories/audit_repository.py)**  
  `SqlAuditRepository`:11
- **[credential_repositories.py](../backend/src/finbot/infrastructure/database/repositories/credential_repositories.py)**  
  `SqlSessionRepository`:14, `SqlEmailTokenRepository`:79
- **[document_repository.py](../backend/src/finbot/infrastructure/database/repositories/document_repository.py)**  
  `SqlDocumentRepository`:26
- **[job_repository.py](../backend/src/finbot/infrastructure/database/repositories/job_repository.py)**  
  `SqlJobRepository`:15
- **[knowledge_base_repository.py](../backend/src/finbot/infrastructure/database/repositories/knowledge_base_repository.py)**  
  `SqlKnowledgeBaseRepository`:15
- **[reconciliation_repository.py](../backend/src/finbot/infrastructure/database/repositories/reconciliation_repository.py)**  
  `SqlReconciliationRepository`:31
- **[tax_repository.py](../backend/src/finbot/infrastructure/database/repositories/tax_repository.py)**  
  `SqlTaxRepository`:23
- **[transaction_repository.py](../backend/src/finbot/infrastructure/database/repositories/transaction_repository.py)**  
  `SqlTransactionRepository`:24
- **[user_repository.py](../backend/src/finbot/infrastructure/database/repositories/user_repository.py)**  
  `SqlUserRepository`:16

#### `backend/src/finbot/infrastructure/database/`

- **[session.py](../backend/src/finbot/infrastructure/database/session.py)**  
  `build_engine`:14, `build_session_factory`:25

#### `backend/src/finbot/infrastructure/database/tables/`

- **[audit_log_entry.py](../backend/src/finbot/infrastructure/database/tables/audit_log_entry.py)**  
  `AuditLogEntry`:16
- **[credentials.py](../backend/src/finbot/infrastructure/database/tables/credentials.py)**  
  `RefreshToken`:21, `EmailToken`:34
- **[document.py](../backend/src/finbot/infrastructure/database/tables/document.py)**  
  `FinancialDocument`:45, `ExtractedField`:83
- **[job.py](../backend/src/finbot/infrastructure/database/tables/job.py)**  
  `Job`:16
- **[knowledge_base.py](../backend/src/finbot/infrastructure/database/tables/knowledge_base.py)**  
  `KnowledgeBaseVersion`:39, `RetrievedEvidence`:69
- **[reconciliation.py](../backend/src/finbot/infrastructure/database/tables/reconciliation.py)**  
  `ReconciliationRun`:49, `ReconciliationRunDocument`:85, `ReconciliationRunImport`:96, `MatchResult`:107, `DiscrepancyFinding`:130
- **[tax.py](../backend/src/finbot/infrastructure/database/tables/tax.py)**  
  `TaxQuery`:57, `TaxCalculation`:122, `QueryCitation`:163, `CalculationCitation`:175, `VerificationResult`:187, `Conversation`:208, `ConversationItem`:223
- **[transaction.py](../backend/src/finbot/infrastructure/database/tables/transaction.py)**  
  `TransactionImport`:44, `TransactionRecord`:95
- **[user.py](../backend/src/finbot/infrastructure/database/tables/user.py)**  
  `User`:20

#### `backend/src/finbot/infrastructure/database/`

- **[unit_of_work.py](../backend/src/finbot/infrastructure/database/unit_of_work.py)**  
  `SqlAlchemyUnitOfWork`:32

#### `backend/src/finbot/infrastructure/email/`

- **[arq_outbox.py](../backend/src/finbot/infrastructure/email/arq_outbox.py)**  
  `JobQueue`:17, `ArqEmailOutbox`:23
- **[smtp_sender.py](../backend/src/finbot/infrastructure/email/smtp_sender.py)**  
  `EmailDeliveryError`:16, `SmtpSettings`:20, `SmtpEmailSender`:30
- **[templates.py](../backend/src/finbot/infrastructure/email/templates.py)**  
  `RenderedEmail`:14, `render_email`:19

#### `backend/src/finbot/infrastructure/embedding/`

- **[local_embedding_service.py](../backend/src/finbot/infrastructure/embedding/local_embedding_service.py)**  
  `LocalEmbeddingService`:39

#### `backend/src/finbot/infrastructure/graph/`

- **[neo4j_knowledge_graph.py](../backend/src/finbot/infrastructure/graph/neo4j_knowledge_graph.py)**  
  `Neo4jKnowledgeGraph`:96

#### `backend/src/finbot/infrastructure/health/`

- **[store_checks.py](../backend/src/finbot/infrastructure/health/store_checks.py)**  
  `build_postgres_check`:14, `build_redis_check`:27, `build_qdrant_check`:39, `build_neo4j_check`:49
- **[timed_probe.py](../backend/src/finbot/infrastructure/health/timed_probe.py)**  
  `TimedProbe`:19

#### `backend/src/finbot/infrastructure/llm/`

- **[anthropic_llm_service.py](../backend/src/finbot/infrastructure/llm/anthropic_llm_service.py)**  
  `AnthropicLlmService`:24
- **[budgeted_llm_service.py](../backend/src/finbot/infrastructure/llm/budgeted_llm_service.py)**  
  `Prices`:23, `BudgetedLlmService`:37
- **[gemini_llm_service.py](../backend/src/finbot/infrastructure/llm/gemini_llm_service.py)**  
  `GeminiLlmService`:38
- **[json_reply.py](../backend/src/finbot/infrastructure/llm/json_reply.py)**  
  `parse_object`:10
- **[openai_compatible_llm_service.py](../backend/src/finbot/infrastructure/llm/openai_compatible_llm_service.py)**  
  `JsonMode`:25, `EndpointOptions`:31, `OpenAiCompatibleLlmService`:39, `strict_schema`:161
- **[recorded_llm_service.py](../backend/src/finbot/infrastructure/llm/recorded_llm_service.py)**  
  `RecordingMode`:18, `recording_key`:23, `RecordedLlmService`:28
- **[spend_ledger.py](../backend/src/finbot/infrastructure/llm/spend_ledger.py)**  
  `FileSpendLedger`:11
- **[unconfigured_llm_service.py](../backend/src/finbot/infrastructure/llm/unconfigured_llm_service.py)**  
  `UnconfiguredLlmService`:9
- **[vllm_llm_service.py](../backend/src/finbot/infrastructure/llm/vllm_llm_service.py)**  
  `VllmLlmService`:16

#### `backend/src/finbot/infrastructure/`

- **[logging.py](../backend/src/finbot/infrastructure/logging.py)**  
  `configure_logging`:23, `describe_stack`:61, `bind_correlation_id`:68, `clear_log_context`:72, `get_logger`:76
- **[metrics.py](../backend/src/finbot/infrastructure/metrics.py)**  
  `exposition`:27

#### `backend/src/finbot/infrastructure/queue/`

- **[arq_job_queue.py](../backend/src/finbot/infrastructure/queue/arq_job_queue.py)**  
  `ArqJobQueue`:26

#### `backend/src/finbot/infrastructure/rate_limiting/`

- **[redis_rate_limiter.py](../backend/src/finbot/infrastructure/rate_limiting/redis_rate_limiter.py)**  
  `storage_key`:13, `RedisRateLimiter`:17

#### `backend/src/finbot/infrastructure/storage/`

- **[filesystem_blob_store.py](../backend/src/finbot/infrastructure/storage/filesystem_blob_store.py)**  
  `FilesystemBlobStore`:14

#### `backend/src/finbot/infrastructure/vector/`

- **[qdrant_vector_index.py](../backend/src/finbot/infrastructure/vector/qdrant_vector_index.py)**  
  `collection_name`:26, `QdrantVectorIndex`:30

#### `backend/src/finbot/interfaces/`

- **[admin_queries.py](../backend/src/finbot/interfaces/admin_queries.py)**  
  `PlatformCounts`:14, `DailyActivity`:31, `UserRow`:40, `InsightArea`:55, `InsightTile`:63, `InsightBreakdown`:70, `Insight`:76, `AccountState`:85, `UserSort`:93, `UserFilter`:101, `UserPage`:109, `AuditRow`:115 (+3 more)
- **[blob_store.py](../backend/src/finbot/interfaces/blob_store.py)**  
  `BlobNotFoundError`:6, `IBlobStore`:9
- **[clock.py](../backend/src/finbot/interfaces/clock.py)**  
  `IClock`:7
- **[consent_withdrawal.py](../backend/src/finbot/interfaces/consent_withdrawal.py)**  
  `IConsentWithdrawalParticipant`:10
- **[document_cipher.py](../backend/src/finbot/interfaces/document_cipher.py)**  
  `CipherIntegrityError`:7, `DataKey`:11, `IDocumentCipher`:16
- **[email_outbox.py](../backend/src/finbot/interfaces/email_outbox.py)**  
  `EmailKind`:8, `OutboundEmail`:19, `IEmailOutbox`:27
- **[embedding_service.py](../backend/src/finbot/interfaces/embedding_service.py)**  
  `EmbeddingUnavailableError`:8, `IEmbeddingService`:11
- **[health_probe.py](../backend/src/finbot/interfaces/health_probe.py)**  
  `ProbeStatus`:8, `ProbeResult`:14, `IHealthProbe`:21
- **[human_check.py](../backend/src/finbot/interfaces/human_check.py)**  
  `IHumanCheck`:6, `NoHumanCheck`:13
- **[identifier_protector.py](../backend/src/finbot/interfaces/identifier_protector.py)**  
  `IIdentifierProtector`:6
- **[job_queue.py](../backend/src/finbot/interfaces/job_queue.py)**  
  `IJobQueue`:7
- **[knowledge_graph.py](../backend/src/finbot/interfaces/knowledge_graph.py)**  
  `GraphUnavailableError`:12, `CitedVersion`:16, `IGraphQuery`:21, `IGraphWriter`:37
- **[llm_service.py](../backend/src/finbot/interfaces/llm_service.py)**  
  `LlmUnavailableError`:8, `LlmResponse`:12, `ILlmService`:20
- **[ocr_engine.py](../backend/src/finbot/interfaces/ocr_engine.py)**  
  `OcrEngineError`:7, `BoundingBox`:11, `OcrLine`:35, `OcrPage`:42, `OcrResult`:50, `IOcrEngine`:58
- **[password_hasher.py](../backend/src/finbot/interfaces/password_hasher.py)**  
  `IPasswordHasher`:6
- **[password_screen.py](../backend/src/finbot/interfaces/password_screen.py)**  
  `IPasswordScreen`:7
- **[pii_masker.py](../backend/src/finbot/interfaces/pii_masker.py)**  
  `PiiMaskingError`:8, `PiiType`:11, `MaskedSpan`:26, `MaskedText`:33, `IPiiMasker`:38
- **[rate_limiter.py](../backend/src/finbot/interfaces/rate_limiter.py)**  
  `IRateLimiter`:6

#### `backend/src/finbot/interfaces/repositories/`

- **[audit_repository.py](../backend/src/finbot/interfaces/repositories/audit_repository.py)**  
  `IAuditRepository`:8
- **[document_repository.py](../backend/src/finbot/interfaces/repositories/document_repository.py)**  
  `IDocumentRepository`:11
- **[email_token_repository.py](../backend/src/finbot/interfaces/repositories/email_token_repository.py)**  
  `IEmailTokenRepository`:11
- **[job_repository.py](../backend/src/finbot/interfaces/repositories/job_repository.py)**  
  `IJobRepository`:11
- **[knowledge_base_repository.py](../backend/src/finbot/interfaces/repositories/knowledge_base_repository.py)**  
  `IKnowledgeBaseRepository`:10
- **[reconciliation_repository.py](../backend/src/finbot/interfaces/repositories/reconciliation_repository.py)**  
  `IReconciliationRepository`:10
- **[session_repository.py](../backend/src/finbot/interfaces/repositories/session_repository.py)**  
  `ISessionRepository`:10
- **[tax_repository.py](../backend/src/finbot/interfaces/repositories/tax_repository.py)**  
  `ITaxRepository`:16
- **[transaction_repository.py](../backend/src/finbot/interfaces/repositories/transaction_repository.py)**  
  `ITransactionRepository`:11
- **[unit_of_work.py](../backend/src/finbot/interfaces/repositories/unit_of_work.py)**  
  `IUnitOfWork`:19
- **[user_repository.py](../backend/src/finbot/interfaces/repositories/user_repository.py)**  
  `IUserRepository`:9

#### `backend/src/finbot/interfaces/`

- **[token_service.py](../backend/src/finbot/interfaces/token_service.py)**  
  `AccessTokenClaims`:12, `IssuedAccessToken`:20, `OpaqueToken`:26, `ITokenService`:31
- **[vector_index.py](../backend/src/finbot/interfaces/vector_index.py)**  
  `VectorIndexUnavailableError`:13, `EvidenceChunk`:17, `TopicMatch`:23, `IVectorQuery`:28, `IVectorIndexWriter`:47

#### `backend/src/finbot/jobs/`

- **[prepare_models.py](../backend/src/finbot/jobs/prepare_models.py)**  
  `main`:14
- **[publish_knowledge_base.py](../backend/src/finbot/jobs/publish_knowledge_base.py)**  
  `publish`:22, `main`:47

#### `backend/src/finbot/jobs/tasks/`

- **[document_ingestion.py](../backend/src/finbot/jobs/tasks/document_ingestion.py)**  
  `run_document_ingestion`:11
- **[email.py](../backend/src/finbot/jobs/tasks/email.py)**  
  `EmailSender`:18, `retry_delay_seconds`:22, `send_transactional_email`:26
- **[maintenance.py](../backend/src/finbot/jobs/tasks/maintenance.py)**  
  `SweeperLike`:30, `ExpiringImports`:34, `sweep_background_work`:38
- **[reconciliation.py](../backend/src/finbot/jobs/tasks/reconciliation.py)**  
  `run_transaction_import`:11, `run_reconciliation`:15
- **[runner_task.py](../backend/src/finbot/jobs/tasks/runner_task.py)**  
  `RunnerLike`:16, `run_once`:20
- **[tax.py](../backend/src/finbot/jobs/tasks/tax.py)**  
  `run_tax_question`:11, `run_tax_calculation`:15

#### `backend/src/finbot/jobs/`

- **[worker.py](../backend/src/finbot/jobs/worker.py)**  
  `ImportRunnerLike`:106, `WorkerRunners`:111, `log_worker_heartbeat`:120, `build_worker_settings`:128, `worker_redis_settings`:201, `build_email_sender`:208, `build_llm`:222, `build_runners`:271, `main`:361

#### `backend/src/finbot/`

- **[main.py](../backend/src/finbot/main.py)**  
  `build_health_probes`:110, `Services`:129, `build_services`:137, `create_app`:320

#### `backend/src/finbot/orchestration/`

- **[evidence_retrieval.py](../backend/src/finbot/orchestration/evidence_retrieval.py)**  
  `RetrievalDeclinedError`:25, `RetrievalRequest`:33, `RetrievalOutcome`:45, `EvidenceRetrieval`:61
- **[import_runner.py](../backend/src/finbot/orchestration/import_runner.py)**  
  `ImportGoneError`:50, `ImportDependencies`:54, `ImportRunner`:61
- **[ingestion_graph.py](../backend/src/finbot/orchestration/ingestion_graph.py)**  
  `accepted_or_rejected`:23, `route_on_confidence`:30, `build_ingestion_graph`:39
- **[ingestion_runner.py](../backend/src/finbot/orchestration/ingestion_runner.py)**  
  `IngestionRunner`:33
- **[job_records.py](../backend/src/finbot/orchestration/job_records.py)**  
  `RunOutcome`:17, `RunResult`:25, `retry_after`:30, `start_job`:34, `finish_job`:45, `JobSweeper`:54
- **[knowledge_base_publisher.py](../backend/src/finbot/orchestration/knowledge_base_publisher.py)**  
  `PublicationError`:23, `PublishAction`:26, `PublishResult`:33, `KnowledgeBasePublisher`:38

#### `backend/src/finbot/orchestration/nodes/ingestion/`

- **[check_quality.py](../backend/src/finbot/orchestration/nodes/ingestion/check_quality.py)**  
  `CheckQuality`:14
- **[classify_document.py](../backend/src/finbot/orchestration/nodes/ingestion/classify_document.py)**  
  `ClassifyDocument`:8
- **[dependencies.py](../backend/src/finbot/orchestration/nodes/ingestion/dependencies.py)**  
  `DocumentGoneError`:21, `IngestionDependencies`:25
- **[extract_fields.py](../backend/src/finbot/orchestration/nodes/ingestion/extract_fields.py)**  
  `ExtractFields`:17
- **[load_document.py](../backend/src/finbot/orchestration/nodes/ingestion/load_document.py)**  
  `LoadDocument`:11
- **[mask_pii.py](../backend/src/finbot/orchestration/nodes/ingestion/mask_pii.py)**  
  `MaskPii`:12
- **[recognize_text.py](../backend/src/finbot/orchestration/nodes/ingestion/recognize_text.py)**  
  `RecognizeText`:7
- **[record_outcome.py](../backend/src/finbot/orchestration/nodes/ingestion/record_outcome.py)**  
  `RecordOutcome`:17, `RejectDocument`:49

#### `backend/src/finbot/orchestration/nodes/reasoning/`

- **[calculation.py](../backend/src/finbot/orchestration/nodes/reasoning/calculation.py)**  
  `StartCalculation`:54, `RetrieveForCalculation`:73, `SelectRule`:99, `ExecuteRule`:113, `CrossCheck`:129, `ExplainResult`:154, `VerifyExplanation`:173, `RecordCalculation`:211
- **[dependencies.py](../backend/src/finbot/orchestration/nodes/reasoning/dependencies.py)**  
  `SubjectGoneError`:17, `ReasoningDependencies`:21
- **[question.py](../backend/src/finbot/orchestration/nodes/reasoning/question.py)**  
  `PrepareQuestion`:51, `RouteQuestion`:102, `TranslateQuestion`:108, `RetrieveForQuestion`:122, `DraftAnswer`:205, `VerifyAnswer`:227, `RecordAnswer`:272
- **[records.py](../backend/src/finbot/orchestration/nodes/reasoning/records.py)**  
  `evidence_summary`:15, `case_summary`:27, `cited_evidence_ids`:41, `verification_notes`:48

#### `backend/src/finbot/orchestration/nodes/reconciliation/`

- **[dependencies.py](../backend/src/finbot/orchestration/nodes/reconciliation/dependencies.py)**  
  `RunGoneError`:16, `RunInputsGoneError`:19, `ReconciliationDependencies`:23
- **[load_inputs.py](../backend/src/finbot/orchestration/nodes/reconciliation/load_inputs.py)**  
  `LoadInputs`:27
- **[match.py](../backend/src/finbot/orchestration/nodes/reconciliation/match.py)**  
  `ExactMatch`:25, `FuzzyMatch`:31, `SemanticMatch`:37, `masked_texts`:53
- **[record_results.py](../backend/src/finbot/orchestration/nodes/reconciliation/record_results.py)**  
  `Reconcile`:15, `RecordResults`:30

#### `backend/src/finbot/orchestration/`

- **[reasoning_graph.py](../backend/src/finbot/orchestration/reasoning_graph.py)**  
  `build_question_graph`:52, `build_calculation_graph`:68
- **[reasoning_runner.py](../backend/src/finbot/orchestration/reasoning_runner.py)**  
  `QuestionRunner`:83, `CalculationRunner`:108
- **[reasoning_state.py](../backend/src/finbot/orchestration/reasoning_state.py)**  
  `QuestionState`:14, `CalculationState`:26
- **[reconciliation_graph.py](../backend/src/finbot/orchestration/reconciliation_graph.py)**  
  `build_reconciliation_graph`:20
- **[reconciliation_runner.py](../backend/src/finbot/orchestration/reconciliation_runner.py)**  
  `ReconciliationRunner`:31
- **[reconciliation_state.py](../backend/src/finbot/orchestration/reconciliation_state.py)**  
  `ReconciliationState`:13
- **[rule_self_check.py](../backend/src/finbot/orchestration/rule_self_check.py)**  
  `alert_text`:18, `report_blocked_rules`:29
- **[state.py](../backend/src/finbot/orchestration/state.py)**  
  `IngestionState`:12

#### `backend/src/finbot/security/`

- **[password_hasher.py](../backend/src/finbot/security/password_hasher.py)**  
  `PasswordTooLongError`:11, `BcryptPasswordHasher`:14
- **[password_screen.py](../backend/src/finbot/security/password_screen.py)**  
  `PasswordScreen`:21
- **[recaptcha.py](../backend/src/finbot/security/recaptcha.py)**  
  `RecaptchaHumanCheck`:13
- **[token_service.py](../backend/src/finbot/security/token_service.py)**  
  `JwtTokenService`:24

#### `backend/src/finbot/services/document_intelligence/`

- **[confidence_scorer.py](../backend/src/finbot/services/document_intelligence/confidence_scorer.py)**  
  `legibility`:13, `score`:27
- **[document_classifier.py](../backend/src/finbot/services/document_intelligence/document_classifier.py)**  
  `classify`:17, `is_kind`:40
- **[field_extractor.py](../backend/src/finbot/services/document_intelligence/field_extractor.py)**  
  `RawField`:83, `extract_salary_certificate`:96, `extract_document`:320, `labels_found`:497
- **[field_normalizer.py](../backend/src/finbot/services/document_intelligence/field_normalizer.py)**  
  `CheckedField`:17, `normalize_value`:23, `check_fields`:30, `consistency_warnings`:51
- **[field_protection.py](../backend/src/finbot/services/document_intelligence/field_protection.py)**  
  `FieldProtector`:18
- **[generic_references.py](../backend/src/finbot/services/document_intelligence/generic_references.py)**  
  `is_generic_reference`:40
- **[image_quality.py](../backend/src/finbot/services/document_intelligence/image_quality.py)**  
  `QualityAssessment`:17, `sharpness`:22, `contrast`:34, `assess`:38
- **[ocr_engine.py](../backend/src/finbot/services/document_intelligence/ocr_engine.py)**  
  `OcrModels`:30, `PaddleOcrEngine`:42
- **[page_renderer.py](../backend/src/finbot/services/document_intelligence/page_renderer.py)**  
  `UnreadableDocumentError`:24, `PageImage`:28, `detect_mime_type`:46, `count_pages`:50, `render_pages`:60
- **[pii_masker.py](../backend/src/finbot/services/document_intelligence/pii_masker.py)**  
  `GlinerPiiMasker`:51, `find_pattern_spans`:108, `apply_masks`:114
- **[text_matching.py](../backend/src/finbot/services/document_intelligence/text_matching.py)**  
  `fold`:13, `similarity`:18, `best_similarity`:22, `leading_similarity`:26, `label_part`:37

#### `backend/src/finbot/services/reasoning/`

- **[calculation_types.py](../backend/src/finbot/services/reasoning/calculation_types.py)**  
  `InputKind`:17, `InputSpec`:23, `CalculationType`:32, `checked_salary_inputs`:72, `stored_inputs`:84, `inputs_from_stored`:94
- **[explanation_drafter.py](../backend/src/finbot/services/reasoning/explanation_drafter.py)**  
  `Exchange`:97, `WorkingLine`:103, `ExplanationDrafter`:108
- **[general_replier.py](../backend/src/finbot/services/reasoning/general_replier.py)**  
  `GeneralReplier`:33
- **[question_translator.py](../backend/src/finbot/services/reasoning/question_translator.py)**  
  `QuestionTranslator`:17
- **[router.py](../backend/src/finbot/services/reasoning/router.py)**  
  `Route`:145, `detect_language`:151, `tax_year_in`:161, `route`:167
- **[rule_registry.py](../backend/src/finbot/services/reasoning/rule_registry.py)**  
  `RuleUnavailableError`:26, `BlockedRule`:36, `RuleRegistry`:42

#### `backend/src/finbot/services/reasoning/rules/`

- **[base.py](../backend/src/finbot/services/reasoning/rules/base.py)**  
  `RuleInputError`:12, `UnsupportedScenarioError`:19, `Slab`:23, `SalaryTaxInputs`:31, `Step`:38, `RuleResult`:44, `WorkedCase`:51, `SalaryTaxRule`:58, `checked_amount`:134
- **[salary_tax_ty2023_v1.py](../backend/src/finbot/services/reasoning/rules/salary_tax_ty2023_v1.py)**
- **[salary_tax_ty2024_v1.py](../backend/src/finbot/services/reasoning/rules/salary_tax_ty2024_v1.py)**
- **[salary_tax_ty2025_v1.py](../backend/src/finbot/services/reasoning/rules/salary_tax_ty2025_v1.py)**
- **[salary_tax_ty2026_v1.py](../backend/src/finbot/services/reasoning/rules/salary_tax_ty2026_v1.py)**
- **[salary_tax_ty2027_v1.py](../backend/src/finbot/services/reasoning/rules/salary_tax_ty2027_v1.py)**

#### `backend/src/finbot/services/reconciliation/`

- **[alignment.py](../backend/src/finbot/services/reconciliation/alignment.py)**  
  `AlignedRecords`:15, `align_sources`:20
- **[certificate_figures.py](../backend/src/finbot/services/reconciliation/certificate_figures.py)**  
  `CertificateFigures`:35, `certificate_figures`:55
- **[certificate_findings.py](../backend/src/finbot/services/reconciliation/certificate_findings.py)**  
  `confirmed_warnings`:25, `tax_field_mismatches`:45
- **[column_mapper.py](../backend/src/finbot/services/reconciliation/column_mapper.py)**  
  `normalise_header`:41, `suggest_mapping`:46
- **[discrepancy_classifier.py](../backend/src/finbot/services/reconciliation/discrepancy_classifier.py)**  
  `ReconciliationResult`:26, `reconcile`:33
- **[document_figures.py](../backend/src/finbot/services/reconciliation/document_figures.py)**  
  `ConfirmedWarning`:23, `DocumentFigures`:30, `document_figures`:42
- **[exact_matcher.py](../backend/src/finbot/services/reconciliation/exact_matcher.py)**  
  `exact_scores`:10
- **[explanations.py](../backend/src/finbot/services/reconciliation/explanations.py)**  
  `money`:19, `month_name`:23, `day`:28, `Wording`:33, `wording`:49, `missing`:84, `inconsistent_amount`:95, `alternate_paid`:129, `confirmed_warning`:159, `duplicate`:166, `totals_disagree`:174, `total_not_sum`:181 (+2 more)
- **[fuzzy_matcher.py](../backend/src/finbot/services/reconciliation/fuzzy_matcher.py)**  
  `fuzzy_scores`:10
- **[matching.py](../backend/src/finbot/services/reconciliation/matching.py)**  
  `ExpectedEntry`:30, `CandidateRecord`:51, `CandidatePair`:67, `MethodScore`:73, `entry_ref`:89, `pay_window`:93, `candidate_pairs`:101, `amount_closeness`:118, `entry_amount_closeness`:125, `date_closeness`:132, `pair_score`:147, `scored`:153
- **[names.py](../backend/src/finbot/services/reconciliation/names.py)**  
  `identity_key`:23, `folded_name`:27, `contains_key`:32, `initials`:38, `name_similarity`:42
- **[recheck.py](../backend/src/finbot/services/reconciliation/recheck.py)**  
  `RecheckOutcome`:18, `recheck`:23
- **[record_crypto.py](../backend/src/finbot/services/reconciliation/record_crypto.py)**  
  `RecordSealer`:13
- **[record_file.py](../backend/src/finbot/services/reconciliation/record_file.py)**  
  `RecordRow`:30, `RecordTable`:36, `detect_file_format`:45, `read_record_file`:53
- **[record_findings.py](../backend/src/finbot/services/reconciliation/record_findings.py)**  
  `RecordEvidence`:29, `missing`:66, `inconsistent_amounts`:101, `duplicates`:178, `unusual_patterns`:210, `severity_for`:270
- **[record_rows.py](../backend/src/finbot/services/reconciliation/record_rows.py)**  
  `ParsedRecord`:34, `RowRejection`:45, `RowVerdicts`:51, `validate_rows`:63, `rejected_rows_file`:79
- **[scorer.py](../backend/src/finbot/services/reconciliation/scorer.py)**  
  `Assignment`:21, `merge`:28, `best_per_pair`:37, `assign`:46, `match_results`:69
- **[semantic_matcher.py](../backend/src/finbot/services/reconciliation/semantic_matcher.py)**  
  `worth_embedding`:25, `entry_text`:30, `record_text`:34, `SemanticMatcher`:38

#### `backend/src/finbot/services/retrieval/`

- **[corpus.py](../backend/src/finbot/services/retrieval/corpus.py)**  
  `CorpusError`:13, `Corpus`:17, `load_corpus`:31
- **[embedding_texts.py](../backend/src/finbot/services/retrieval/embedding_texts.py)**  
  `version_text`:6, `topic_text`:10
- **[evidence_assembler.py](../backend/src/finbot/services/retrieval/evidence_assembler.py)**  
  `EvidencePool`:35
- **[retriever.py](../backend/src/finbot/services/retrieval/retriever.py)**  
  `RetrievalUnavailableError`:40, `EvidenceQuery`:44, `EvidenceSet`:54, `EvidenceRetriever`:59
- **[topic_lookup.py](../backend/src/finbot/services/retrieval/topic_lookup.py)**  
  `detect_topics`:9

#### `backend/src/finbot/services/verification/`

- **[claim_checker.py](../backend/src/finbot/services/verification/claim_checker.py)**  
  `evidence_figures`:17, `check_draft`:26
- **[figures.py](../backend/src/finbot/services/verification/figures.py)**  
  `figures`:77, `figures_in_words`:96, `known_figures`:121
- **[verification_service.py](../backend/src/finbot/services/verification/verification_service.py)**  
  `VerificationService`:68

### Frontend

#### `frontend/src/features/admin/api/`

- **[adminApi.ts](../frontend/src/features/admin/api/adminApi.ts)**  
  `Overview`:5, `AdminUser`:6, `UserPage`:7, `AuditEntry`:8, `Escalation`:9, `Insight`:10, `InsightArea`:11, `Role`:12, `AccountAction`:13, `ADMIN_QUERY_KEY`:15, `fetchInsight`:25, `fetchOverview`:29 (+7 more)

#### `frontend/src/features/admin/pages/`

- **[AdminSections.tsx](../frontend/src/features/admin/pages/AdminSections.tsx)**

#### `frontend/src/features/auth/api/`

- **[authApi.ts](../frontend/src/features/auth/api/authApi.ts)**  
  `RegistrationRequest`:4, `PasswordResetConfirmation`:5, `register`:15, `verifyEmail`:19, `requestPasswordReset`:23, `confirmPasswordReset`:27

#### `frontend/src/features/auth/components/`

- **[AuthPage.tsx](../frontend/src/features/auth/components/AuthPage.tsx)**  
  `AuthPage`:72

#### `frontend/src/features/auth/`

- **[formSchemas.ts](../frontend/src/features/auth/formSchemas.ts)**  
  `registrationSchema`:15, `loginSchema`:25, `resetRequestSchema`:30, `newPasswordSchema`:34, `RegistrationValues`:38, `LoginValues`:39, `ResetRequestValues`:40, `NewPasswordValues`:41, `toRegistrationRequest`:43

#### `frontend/src/features/auth/pages/`

- **[ForgotPasswordPage.tsx](../frontend/src/features/auth/pages/ForgotPasswordPage.tsx)**  
  `ForgotPasswordPage`:15
- **[LoginPage.tsx](../frontend/src/features/auth/pages/LoginPage.tsx)**  
  `LoginPage`:35
- **[RegisterPage.tsx](../frontend/src/features/auth/pages/RegisterPage.tsx)**  
  `RegisterPage`:36
- **[ResetPasswordPage.tsx](../frontend/src/features/auth/pages/ResetPasswordPage.tsx)**  
  `ResetPasswordPage`:20
- **[VerifyEmailPage.tsx](../frontend/src/features/auth/pages/VerifyEmailPage.tsx)**  
  `VerifyEmailPage`:13

#### `frontend/src/features/documents/api/`

- **[documentsApi.ts](../frontend/src/features/documents/api/documentsApi.ts)**  
  `DocumentSummary`:5, `DocumentDetail`:6, `DocumentField`:7, `FieldCheck`:8, `DocumentStatus`:9, `DocumentType`:10, `RejectionReason`:11, `DOCUMENTS_QUERY_KEY`:13, `documentQueryKey`:14, `PROCESSING_STATUSES`:16, `UploadRequest`:26, `uploadDocument`:32 (+7 more)

#### `frontend/src/features/documents/components/`

- **[DocumentList.tsx](../frontend/src/features/documents/components/DocumentList.tsx)**  
  `DocumentList`:9
- **[FieldEditor.tsx](../frontend/src/features/documents/components/FieldEditor.tsx)**  
  `FieldEditor`:17
- **[FieldList.tsx](../frontend/src/features/documents/components/FieldList.tsx)**  
  `FieldList`:14
- **[SourcePreview.tsx](../frontend/src/features/documents/components/SourcePreview.tsx)**  
  `SourcePreview`:12
- **[StatusBadge.tsx](../frontend/src/features/documents/components/StatusBadge.tsx)**  
  `StatusBadge`:14
- **[UploadForm.tsx](../frontend/src/features/documents/components/UploadForm.tsx)**  
  `latestCompletedTaxYear`:17, `UploadForm`:36

#### `frontend/src/features/documents/`

- **[documentWording.ts](../frontend/src/features/documents/documentWording.ts)**  
  `DOCUMENT_TYPE_LABELS`:3, `documentTitle`:10, `STATUS_LABELS`:14, `REJECTION_MESSAGES`:24, `describeIssue`:57, `itemParts`:114, `monthlyParts`:146, `periodLabel`:155, `fieldLabel`:160
- **[fieldDisplay.ts](../frontend/src/features/documents/fieldDisplay.ts)**  
  `currentValue`:29, `displayValue`:33, `editableText`:46

#### `frontend/src/features/documents/pages/`

- **[DocumentReviewPage.tsx](../frontend/src/features/documents/pages/DocumentReviewPage.tsx)**  
  `DocumentReviewPage`:26
- **[DocumentsPage.tsx](../frontend/src/features/documents/pages/DocumentsPage.tsx)**  
  `POLL_INTERVAL_MS`:10, `DocumentsPage`:12

#### `frontend/src/features/profile/api/`

- **[profileApi.ts](../frontend/src/features/profile/api/profileApi.ts)**  
  `ProfileUpdateRequest`:6, `PasswordChangeRequest`:7, `WithdrawalImpact`:8, `WithdrawalConsequence`:9, `fetchProfile`:25, `updateProfile`:29, `changePassword`:33, `resendVerificationEmail`:40, `fetchWithdrawalImpact`:44, `grantConsent`:48, `withdrawConsent`:52, `fetchActiveSessions`:60 (+3 more)

#### `frontend/src/features/profile/components/`

- **[AccountDetailsForm.tsx](../frontend/src/features/profile/components/AccountDetailsForm.tsx)**  
  `AccountDetailsForm`:29
- **[ConsentSection.tsx](../frontend/src/features/profile/components/ConsentSection.tsx)**  
  `WITHDRAWAL_IMPACT_QUERY_KEY`:15, `ConsentSection`:37
- **[DevicesSection.tsx](../frontend/src/features/profile/components/DevicesSection.tsx)**  
  `DevicesSection`:16
- **[PasswordChangeForm.tsx](../frontend/src/features/profile/components/PasswordChangeForm.tsx)**  
  `PasswordChangeForm`:17
- **[VerificationNotice.tsx](../frontend/src/features/profile/components/VerificationNotice.tsx)**  
  `VerificationNotice`:7
- **[YourDataSection.tsx](../frontend/src/features/profile/components/YourDataSection.tsx)**  
  `YourDataSection`:122

#### `frontend/src/features/profile/`

- **[formSchemas.ts](../frontend/src/features/profile/formSchemas.ts)**  
  `accountDetailsSchema`:12, `passwordChangeSchema`:29, `AccountDetailsValues`:37, `PasswordChangeValues`:38

#### `frontend/src/features/profile/pages/`

- **[ProfilePage.tsx](../frontend/src/features/profile/pages/ProfilePage.tsx)**  
  `ProfilePage`:198

#### `frontend/src/features/reconciliation/api/`

- **[importsApi.ts](../frontend/src/features/reconciliation/api/importsApi.ts)**  
  `TransactionImport`:5, `ImportPreview`:6, `ColumnMapping`:7, `ImportStatus`:8, `RecordField`:9, `DateFormat`:10, `IMPORTS_QUERY_KEY`:12, `importQueryKey`:13, `previewQueryKey`:14, `WORKING_STATUSES`:17, `XLSX_TYPE`:18, `recordFileType`:28 (+6 more)
- **[reconciliationApi.ts](../frontend/src/features/reconciliation/api/reconciliationApi.ts)**  
  `Run`:5, `RunReport`:6, `Finding`:7, `FindingDetail`:8, `Thresholds`:9, `RunStatus`:10, `FindingType`:11, `Severity`:12, `MatchMethod`:13, `ResolutionStatus`:14, `PairedMonth`:15, `RecordView`:16 (+18 more)

#### `frontend/src/features/reconciliation/components/`

- **[FindingDecision.tsx](../frontend/src/features/reconciliation/components/FindingDecision.tsx)**  
  `FindingDecision`:89
- **[ImportList.tsx](../frontend/src/features/reconciliation/components/ImportList.tsx)**  
  `ImportList`:8
- **[ImportOutcome.tsx](../frontend/src/features/reconciliation/components/ImportOutcome.tsx)**  
  `ImportOutcome`:77
- **[ImportUploadForm.tsx](../frontend/src/features/reconciliation/components/ImportUploadForm.tsx)**  
  `describeUploadError`:28, `ImportUploadForm`:42
- **[MappingForm.tsx](../frontend/src/features/reconciliation/components/MappingForm.tsx)**  
  `mappingProblem`:24, `MappingForm`:35
- **[ReportSections.tsx](../frontend/src/features/reconciliation/components/ReportSections.tsx)**  
  `FindingList`:15, `PairedMonths`:38
- **[RunRequestForm.tsx](../frontend/src/features/reconciliation/components/RunRequestForm.tsx)**  
  `RunRequestForm`:29
- **[ThresholdsFields.tsx](../frontend/src/features/reconciliation/components/ThresholdsFields.tsx)**  
  `ThresholdsFields`:23

#### `frontend/src/features/reconciliation/pages/`

- **[FindingPage.tsx](../frontend/src/features/reconciliation/pages/FindingPage.tsx)**  
  `FindingPage`:139
- **[ImportPage.tsx](../frontend/src/features/reconciliation/pages/ImportPage.tsx)**  
  `ImportPage`:12
- **[ImportsPage.tsx](../frontend/src/features/reconciliation/pages/ImportsPage.tsx)**  
  `POLL_INTERVAL_MS`:10, `ImportsPage`:12
- **[ReconciliationPage.tsx](../frontend/src/features/reconciliation/pages/ReconciliationPage.tsx)**  
  `ReconciliationPage`:43
- **[RunReportPage.tsx](../frontend/src/features/reconciliation/pages/RunReportPage.tsx)**  
  `RunReportPage`:108

#### `frontend/src/features/reconciliation/`

- **[reconciliationWording.ts](../frontend/src/features/reconciliation/reconciliationWording.ts)**  
  `IMPORT_STATUS_TEXT`:10, `RECORD_FIELD_TEXT`:19, `REQUIRED_FIELDS`:28, `OPTIONAL_FIELDS`:29, `DATE_FORMATS`:30, `ROW_REASON_TEXT`:37, `FILE_REASON_TEXT`:46, `RUN_STATUS_TEXT`:62, `RUN_FAILURE_TEXT`:69, `FINDING_TYPE_TEXT`:76, `SEVERITY_TEXT`:84, `METHOD_TEXT`:90 (+7 more)

#### `frontend/src/features/tax/api/`

- **[taxApi.ts](../frontend/src/features/tax/api/taxApi.ts)**  
  `Question`:5, `QuestionSummary`:6, `Evidence`:7, `QueryOutcome`:8, `EffectiveDateSource`:9, `RetrievalMode`:10, `CalculationType`:11, `CalculationInput`:12, `Calculation`:13, `CalculationSummary`:14, `CalculationOutcome`:15, `RunStatus`:16 (+27 more)

#### `frontend/src/features/tax/chat/`

- **[Attachments.tsx](../frontend/src/features/tax/chat/Attachments.tsx)**  
  `Attachment`:5, `badgeOf`:14, `AttachmentTray`:36
- **[CalculationCard.tsx](../frontend/src/features/tax/chat/CalculationCard.tsx)**  
  `CalculationCard`:11
- **[ChatMessages.tsx](../frontend/src/features/tax/chat/ChatMessages.tsx)**  
  `STAGES`:29, `UserMessage`:35, `WorkingIndicator`:50, `AssistantMessage`:276
- **[ChatPage.tsx](../frontend/src/features/tax/chat/ChatPage.tsx)**  
  `ChatActions`:36, `ChatPageProps`:43, `ChatPage`:103
- **[Composer.tsx](../frontend/src/features/tax/chat/Composer.tsx)**  
  `Composer`:19, `PlusTrigger`:115
- **[ConversationList.tsx](../frontend/src/features/tax/chat/ConversationList.tsx)**  
  `ConversationList`:213
- **[conversations.ts](../frontend/src/features/tax/chat/conversations.ts)**  
  `ConversationSummary`:9, `ConversationGroup`:15, `summarise`:22, `groupByDate`:32, `useConversations`:58
- **[income.ts](../frontend/src/features/tax/chat/income.ts)**  
  `Income`:19, `readIncome`:31, `currentTaxYear`:44
- **[intent.ts](../frontend/src/features/tax/chat/intent.ts)**  
  `ChatMode`:3, `Intent`:5, `withoutYears`:29, `detectIntent`:33
- **[ItemActions.tsx](../frontend/src/features/tax/chat/ItemActions.tsx)**  
  `ItemActions`:9
- **[language.ts](../frontend/src/features/tax/chat/language.ts)**  
  `isUrduScript`:3
- **[polling.ts](../frontend/src/features/tax/chat/polling.ts)**  
  `POLL_INTERVAL_MS`:1

#### `frontend/src/features/tax/components/`

- **[EvidenceList.tsx](../frontend/src/features/tax/components/EvidenceList.tsx)**  
  `EvidenceList`:8, `Disclaimer`:26
- **[QuestionCard.tsx](../frontend/src/features/tax/components/QuestionCard.tsx)**  
  `QuestionCard`:69

#### `frontend/src/features/tax/pages/`

- **[AskPage.tsx](../frontend/src/features/tax/pages/AskPage.tsx)**  
  `POLL_INTERVAL_MS`:20, `TAX_YEARS`:21, `AskPage`:59
- **[CalculatePage.tsx](../frontend/src/features/tax/pages/CalculatePage.tsx)**  
  `CalculatePage`:158
- **[CalculationPage.tsx](../frontend/src/features/tax/pages/CalculationPage.tsx)**  
  `CalculationPage`:108

#### `frontend/src/features/tax/`

- **[taxWording.ts](../frontend/src/features/tax/taxWording.ts)**  
  `WORKING_TEXT`:9, `OUTCOME_TEXT`:16, `DATE_SOURCE_TEXT`:25, `DEGRADED_TEXT`:32, `QUESTION_EXPLAINED`:39, `CASE_REASON_TEXT`:48, `ESCALATION_TEXT`:63, `FAILURE_TEXT`:66, `CALCULATION_OUTCOME_TEXT`:73, `UNEXPLAINED_TEXT`:79, `FIELD_REASON_TEXT`:82, `percent`:91

#### `frontend/src/`

- **[main.tsx](../frontend/src/main.tsx)**

#### `frontend/src/routes/`

- **[AdminLayout.tsx](../frontend/src/routes/AdminLayout.tsx)**  
  `AdminLayout`:74
- **[AppLayout.tsx](../frontend/src/routes/AppLayout.tsx)**  
  `AppLayout`:20

#### `frontend/src/routes/chat/`

- **[ItemCards.tsx](../frontend/src/routes/chat/ItemCards.tsx)**  
  `ItemCard`:214

#### `frontend/src/routes/`

- **[ChatRoute.tsx](../frontend/src/routes/ChatRoute.tsx)**  
  `ChatRoute`:176
- **[ChatShell.tsx](../frontend/src/routes/ChatShell.tsx)**  
  `ChatShell`:37
- **[ErrorPage.tsx](../frontend/src/routes/ErrorPage.tsx)**  
  `NotFoundPage`:44, `ErrorPage`:54
- **[HomeRoute.tsx](../frontend/src/routes/HomeRoute.tsx)**  
  `HomeRoute`:11
- **[LandingPage.tsx](../frontend/src/routes/LandingPage.tsx)**  
  `LandingPage`:311
- **[LegalPage.tsx](../frontend/src/routes/LegalPage.tsx)**  
  `PrivacyPage`:188, `TermsPage`:192
- **[RequireAdmin.tsx](../frontend/src/routes/RequireAdmin.tsx)**  
  `RequireAdmin`:6
- **[RequireMember.tsx](../frontend/src/routes/RequireMember.tsx)**  
  `RequireMember`:5
- **[RequireSession.tsx](../frontend/src/routes/RequireSession.tsx)**  
  `RequireSession`:5
- **[router.tsx](../frontend/src/routes/router.tsx)**  
  `routes`:39, `router`:225
- **[SignedInHome.tsx](../frontend/src/routes/SignedInHome.tsx)**  
  `SignedInHome`:4
- **[StatusPage.tsx](../frontend/src/routes/StatusPage.tsx)**  
  `StatusPage`:8

#### `frontend/src/shared/components/`

- **[Aurora.tsx](../frontend/src/shared/components/Aurora.tsx)**  
  `Aurora`:12
- **[BackButton.tsx](../frontend/src/shared/components/BackButton.tsx)**  
  `BackButton`:4
- **[ChatCard.tsx](../frontend/src/shared/components/ChatCard.tsx)**  
  `ChatCardTone`:5, `ChatCard`:24
- **[Dropdown.tsx](../frontend/src/shared/components/Dropdown.tsx)**  
  `DropdownOption`:4, `Dropdown`:24
- **[FormAlert.tsx](../frontend/src/shared/components/FormAlert.tsx)**  
  `FormAlert`:9
- **[HumanCheck.tsx](../frontend/src/shared/components/HumanCheck.tsx)**  
  `RECAPTCHA_SITE_KEY`:25, `HUMAN_CHECK_ON`:27, `NEED_HUMAN`:29, `HumanCheckHandle`:55, `HumanCheck`:59
- **[Loading.tsx](../frontend/src/shared/components/Loading.tsx)**  
  `PageLoader`:6, `Loading`:25, `RouteProgress`:34
- **[Logo.tsx](../frontend/src/shared/components/Logo.tsx)**  
  `BRAND_NAVY`:8, `Monogram`:16, `LogoMark`:36, `Logo`:59
- **[SubmitButton.tsx](../frontend/src/shared/components/SubmitButton.tsx)**  
  `SubmitButton`:11
- **[SystemStatus.tsx](../frontend/src/shared/components/SystemStatus.tsx)**  
  `SystemStatus`:3
- **[TextField.tsx](../frontend/src/shared/components/TextField.tsx)**  
  `TextField`:11

#### `frontend/src/shared/hooks/`

- **[useReadiness.ts](../frontend/src/shared/hooks/useReadiness.ts)**  
  `READINESS_QUERY_KEY`:5, `useReadiness`:8
- **[useTheme.ts](../frontend/src/shared/hooks/useTheme.ts)**  
  `Theme`:3, `DARK_MODE_ENABLED`:5, `applyInitialTheme`:22, `useTheme`:26

#### `frontend/src/shared/lib/`

- **[apiClient.ts](../frontend/src/shared/lib/apiClient.ts)**  
  `apiClient`:16, `LivenessResponse`:43, `ReadinessResponse`:44
- **[fieldSchemas.ts](../frontend/src/shared/lib/fieldSchemas.ts)**  
  `MIN_PASSWORD_LENGTH`:3, `newPasswordField`:7, `NAME_DIGITS`:15, `NAME_SYMBOLS`:16, `NAME_TOO_SHORT`:18, `fullNameProblem`:20, `fullNameField`:31, `emailField`:41, `PASSWORDS_DIFFER`:43
- **[forms.ts](../frontend/src/shared/lib/forms.ts)**  
  `applyFieldProblems`:7, `hasFieldErrors`:23, `onSubmitOf`:27
- **[healthApi.ts](../frontend/src/shared/lib/healthApi.ts)**  
  `fetchReadiness`:5
- **[http.ts](../frontend/src/shared/lib/http.ts)**  
  `API_BASE_URL`:3, `CORRELATION_ID_HEADER`:5, `FieldProblem`:9, `ApiProblem`:16, `ApiError`:31, `toApiError`:65, `hasProblemCode`:85, `createHttpClient`:93
- **[linkToken.ts](../frontend/src/shared/lib/linkToken.ts)**  
  `readLinkToken`:1
- **[money.ts](../frontend/src/shared/lib/money.ts)**  
  `formatMoney`:3
- **[problemMessages.ts](../frontend/src/shared/lib/problemMessages.ts)**  
  `UserFacingError`:77, `describeError`:81, `describeFieldProblem`:99
- **[queryKeys.ts](../frontend/src/shared/lib/queryKeys.ts)**  
  `PROFILE_QUERY_KEY`:1

#### `frontend/src/shared/panel/`

- **[SidePanel.tsx](../frontend/src/shared/panel/SidePanel.tsx)**  
  `SidePanelProvider`:25, `useSidePanel`:34, `SidePanel`:44

#### `frontend/src/shared/password/`

- **[PasswordStrength.tsx](../frontend/src/shared/password/PasswordStrength.tsx)**  
  `PasswordStrength`:86

#### `frontend/src/shared/session/`

- **[sessionApi.ts](../frontend/src/shared/session/sessionApi.ts)**  
  `Credentials`:9, `logIn`:15, `refreshSession`:25, `logOut`:47
- **[sessionStore.ts](../frontend/src/shared/session/sessionStore.ts)**  
  `Account`:3, `SessionResponse`:4, `SessionState`:6, `sessionStore`:25
- **[useSession.ts](../frontend/src/shared/session/useSession.ts)**  
  `RESTORE_SESSION_QUERY_KEY`:7, `useSession`:9, `useRestoreSession`:13

#### `frontend/src/test/`

- **[documentFixtures.ts](../frontend/src/test/documentFixtures.ts)**  
  `DOCUMENT_ID`:7, `aDocument`:9, `aField`:23, `aDetail`:37
- **[reconciliationFixtures.ts](../frontend/src/test/reconciliationFixtures.ts)**  
  `IMPORT_ID`:5, `RUN_ID`:6, `FINDING_ID`:7, `RECORD_ID`:8, `COPY_ID`:9, `DOCUMENT_ID`:10, `anImport`:15, `aPreview`:43, `aRun`:65, `aFinding`:86, `aRecord`:115, `aReport`:130 (+1 more)
- **[renderWithProviders.tsx](../frontend/src/test/renderWithProviders.tsx)**  
  `renderAtRoute`:10
- **[renderWithQueryClient.tsx](../frontend/src/test/renderWithQueryClient.tsx)**  
  `renderWithQueryClient`:5
- **[sessionFixtures.ts](../frontend/src/test/sessionFixtures.ts)**  
  `anAccount`:4, `aSession`:17, `signIn`:29
- **[setup.ts](../frontend/src/test/setup.ts)**  
  `server`:8
- **[taxFixtures.ts](../frontend/src/test/taxFixtures.ts)**  
  `QUERY_ID`:5, `CONVERSATION_ID`:6, `CALCULATION_ID`:7, `DISCLAIMER`:8, `anEvidence`:11, `aQuestion`:23, `aCalculationType`:52, `aCalculation`:87
