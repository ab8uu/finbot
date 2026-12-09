# FinBot project structure

Where each feature lives. Backend paths are under `backend/src/finbot/`, frontend paths under `frontend/src/`. For exact line numbers see [code-map.md](code-map.md).

## How a request flows

1. **Website page:** `routes/` for the chat and its cards, `features/<feature>/pages/` for sign-in, settings and admin
2. **API call:** `features/<feature>/api/`
3. **Endpoint:** `api/routers/<feature>_router.py`
4. **Use case:** `application/<feature>_service.py`
5. **Database:** `infrastructure/database/` (`repositories/` and `tables/`)

Slow work goes through the background worker:

6. **Job queue:** `infrastructure/queue/` (Redis)
7. **Worker:** `jobs/worker.py` and `jobs/tasks/`
8. **Pipeline:** `orchestration/*_graph.py` and `orchestration/nodes/`
9. **AI building blocks:** `services/`
10. **Result:** saved to the database, and the page polls the job until it is done.

## Backend layers

| Folder | Holds |
|---|---|
| `main.py` | Builds every service and the FastAPI app |
| `config.py` | Settings from `.env` |
| `api/` | Endpoints, request and response schemas, sign-in and rate-limit checks, error responses |
| `application/` | One service per user action |
| `domain/` | Business rules and models, with no database or network code |
| `interfaces/` | Abstract ports the application depends on |
| `infrastructure/` | Real implementations: PostgreSQL, Qdrant, Neo4j, Redis, Claude, email, encryption, file storage |
| `orchestration/` | LangGraph pipelines and their runners |
| `services/` | OCR, masking, extraction, retrieval, tax rules, verification, matching |
| `jobs/` | Background worker and its tasks |
| `security/` | Password hashing and screening, tokens, reCAPTCHA |

## Features

### UC-01 to UC-03: Accounts

| Feature | Backend | Frontend |
|---|---|---|
| Sign up, email confirmation | `application/registration_service.py`, `api/routers/auth_router.py` | `features/auth/pages/RegisterPage.tsx` |
| Sign in, lockout, sessions | `application/authentication_service.py`, `application/session_issuer.py`, `security/token_service.py` | `features/auth/pages/LoginPage.tsx` |
| Password reset | `application/password_reset_service.py` | `features/auth/pages/` |
| Password rules and strength | `domain/password_policy.py`, `security/password_screen.py`, `security/password_hasher.py` | `shared/password/PasswordStrength.tsx` |
| reCAPTCHA | `security/recaptcha.py` | `shared/components/HumanCheck.tsx` |
| Profile, consent, account deletion | `application/profile_service.py`, `application/consent_service.py`, `application/account_closure_service.py`, `api/routers/profile_router.py` | `features/profile/`, `routes/ProfileRoute.tsx` |

### UC-04 to UC-06: Documents

| Feature | Backend | Frontend |
|---|---|---|
| Upload and encrypted storage | `application/document_service.py`, `api/routers/document_router.py`, `infrastructure/storage/`, `infrastructure/crypto/` | `routes/ChatRoute.tsx` (the + menu), `routes/YourFilesSection.tsx` (Settings, Privacy & data) |
| Document pipeline | `orchestration/ingestion_graph.py`, `orchestration/nodes/ingestion/` | |
| OCR | `services/document_intelligence/ocr_engine.py`, `page_renderer.py`, `image_quality.py` | |
| PII masking (UC-05) | `services/document_intelligence/pii_masker.py` | |
| Detecting the kind, and field extraction | `orchestration/nodes/ingestion/classify_document.py`, `services/document_intelligence/document_classifier.py`, `field_extractor.py`, `confidence_scorer.py`, `domain/document_kinds.py` | |
| Review and confirm fields (UC-06) | `application/document_review_service.py` | `routes/chat/DocumentDetails.tsx` (inside the document card) |

### UC-07 to UC-09: Reconciliation

| Feature | Backend | Frontend |
|---|---|---|
| Import bank records (CSV, Excel) | `application/transaction_import_service.py`, `application/statement_import_service.py`, `services/reconciliation/column_mapper.py`, `api/routers/transaction_router.py` | `features/reconciliation/` |
| Run reconciliation (UC-08) | `application/reconciliation_service.py`, `orchestration/reconciliation_graph.py`, `orchestration/nodes/reconciliation/` | `routes/chat/ItemCards.tsx`, `routes/chat/RunDetails.tsx` |
| Matching | `services/reconciliation/exact_matcher.py`, `fuzzy_matcher.py`, `semantic_matcher.py`, `scorer.py` | |
| Findings and their wording | `services/reconciliation/discrepancy_classifier.py`, `explanations.py` | |
| Accept, dismiss, escalate (UC-09) | `application/finding_service.py`, `api/routers/reconciliation_router.py` | `routes/chat/RunDetails.tsx`, `features/reconciliation/components/FindingDecision.tsx` |

### UC-10 to UC-12: Tax questions and calculation

| Feature | Backend | Frontend |
|---|---|---|
| Chat page and message box | `application/conversation_service.py` | `features/tax/chat/ChatPage.tsx`, `Composer.tsx`, `ChatMessages.tsx` |
| Reading the mode and tax year from the message | | `features/tax/chat/intent.ts` |
| Greetings answered instantly | `domain/small_talk.py` | |
| Ask a question (UC-10) | `application/tax_question_service.py`, `api/routers/tax_router.py` | |
| Question pipeline | `orchestration/reasoning_graph.py`, `orchestration/nodes/reasoning/question.py` | |
| Routing and Urdu translation | `services/reasoning/router.py`, `question_translator.py`, `general_replier.py` | |
| Law retrieval (UC-12) | `services/retrieval/retriever.py`, `orchestration/evidence_retrieval.py`, `infrastructure/vector/`, `infrastructure/graph/` | |
| Answer drafting | `services/reasoning/explanation_drafter.py`, `infrastructure/llm/` | |
| Follow-up questions when facts are missing | `services/reasoning/explanation_drafter.py` (rule 5), `orchestration/nodes/reasoning/question.py` | `features/tax/chat/ChatMessages.tsx` (`FollowUps`) |
| Claim verification | `services/verification/verification_service.py`, `claim_checker.py` | |
| Tax calculation (UC-11) | `application/tax_calculation_service.py`, `services/reasoning/rule_registry.py`, `services/reasoning/rules/` | `features/tax/chat/CalculationCard.tsx` |
| Claude spending limit | `infrastructure/llm/budgeted_llm_service.py` | |
| Law text by tax year | `backend/corpus/` | |

### Admin dashboard

| Feature | Backend | Frontend |
|---|---|---|
| Overview, users, escalations, activity, spend | `application/admin_service.py`, `api/routers/admin_router.py`, `infrastructure/database/admin_queries.py`, `admin_insights.py` | `features/admin/pages/AdminSections.tsx`, `routes/AdminLayout.tsx` |

### Website frame

| Feature | Where |
|---|---|
| All page routes | `frontend/src/routes/router.tsx` |
| Landing page | `frontend/src/routes/LandingPage.tsx` |
| Sign-in guards | `frontend/src/routes/RequireSession.tsx`, `RequireMember.tsx`, `RequireAdmin.tsx` |
| Shared components, API client, error messages | `frontend/src/shared/` |

## Other folders

| Folder | Holds |
|---|---|
| `backend/alembic/` | Database migrations |
| `backend/corpus/` | Verified Income Tax Ordinance text, 2023 to 2027 |
| `backend/training/` | Fine-tuning code for bge-m3 and GLiNER |
| `backend/scripts/` | Evaluations, seeding, admin creation, code map |
| `backend/tests/`, `frontend/tests/` | Automated tests |
| `deploy/` | Caddy (HTTPS), backups, monitoring |
| `demo/` | Sample files for the demo |
| `docs/` | Decisions, deployment, operations, evaluations |
