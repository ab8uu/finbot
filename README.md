# FinBot

AI-based neuro-symbolic tax compliance and financial discrepancy intelligence platform for Pakistan. FYP P-26-S-01, FAST-NUCES Chiniot-Faisalabad.

- **Requirements:** the SRS (chapters 2–4). It is the source of truth.
- **Construction rules:** `FINBOT_IMPLEMENTATION_BRIEF.txt` (architecture, standards, build order).
- **Decisions and deviations:** [docs/decisions.md](docs/decisions.md).

**Scope of this codebase:** the 40% milestone, UC-01 to UC-12. Nothing else is built or scaffolded.

## Status

| Milestone | Scope | State |
|---|---|---|
| M0 | Foundation: tooling, guardrails, health endpoint, demo fixtures | done |
| M1 | Accounts (UC-01 to UC-03): registration, email confirmation, sign-in, sessions, password reset, profile, consent | done |
| M2 | Documents (UC-04 to UC-06): upload, local OCR, PII masking, extraction with confidence, review and correction | done |
| M3 | Transactions and reconciliation (UC-07 to UC-09): CSV/XLSX import with column mapping, exact, fuzzy and semantic matching, findings with explanations, resolve, accept and escalate | done |
| M4 | Knowledge base and retrieval (UC-12): curated, verified Income Tax Ordinance corpus, Qdrant index and Neo4j provision graph with effective dates, version-correct two-level retrieval with degraded modes | done |
| M5 | Reasoning and verification (UC-10, UC-11) | next |
| M6 | Hardening | planned |

## Prerequisites

| Tool | Version | Notes |
|---|---|---|
| Python | 3.12 | installed by `uv` automatically |
| uv | 0.11+ | Python dependencies and lockfile |
| Node.js | 24 | |
| pnpm | 12 (`npm i -g pnpm`) | frontend dependencies and lockfile |
| Docker Desktop | current | needs **WSL 2** on Windows (`wsl --install` as Administrator, then reboot) |

## First run

```bash
cp .env.example .env            # then set the passwords and the three keys (see comments)
docker compose up --build       # stores, mailhog, migrate, prepare-models, publish-knowledge-base, api, worker
```

- API: http://localhost:8000/api/v1/health/ready (OpenAPI docs at `/docs`)
- MailHog: http://localhost:8025. Every email FinBot sends (confirmations, resets, notices) lands here; nothing leaves the machine.
- The first `up` downloads the OCR, PII and embedding model weights (about 3.8 GB) into a volume; later starts reuse them. The worker holds all three models, about 5 GB of RAM, so give Docker Desktop at least 8 GB.
- First Platform Admin: set `FINBOT_ADMIN_EMAIL` and `FINBOT_ADMIN_PASSWORD` in `.env` before the first `up`. Registration (UC-01) cannot create admins, by design.

Frontend dev server (proxies `/api` to the backend on :8000):

```bash
cd frontend && pnpm install && pnpm dev    # http://localhost:5173
```

## Everyday commands

Backend (`cd backend`):

| Purpose | Command |
|---|---|
| Install | `uv sync` |
| Unit, contract and fixture tests | `uv run pytest tests --ignore=tests/integration` |
| Integration tests (Docker) | `uv run pytest tests/integration` |
| Coverage gate | `uv run pytest tests --ignore=tests/integration --cov --cov-report=json:coverage.json && uv run python scripts/check_coverage.py coverage.json` |
| Lint and format | `uv run ruff check . && uv run ruff format .` |
| Types | `uv run mypy src scripts training tests` |
| Architecture contract | `uv run lint-imports` |
| Security | `uv run bandit -c pyproject.toml -r src` |
| Export OpenAPI | `uv run python -m scripts.export_openapi` |
| Regenerate demo fixtures | see `tests/fixtures/demo/README.md` |
| Fetch model weights (once) | `uv run python -m finbot.jobs.prepare_models` |
| Real-model tests only | `uv run pytest tests/models` |
| Model accuracy on the demo fixtures | `uv run python -m scripts.evaluate_models` |
| Reconciliation accuracy and speed | `uv run python -m scripts.evaluate_reconciliation` |
| Publish the knowledge base (UC-12; a no-op when unchanged) | `uv run python -m finbot.jobs.publish_knowledge_base` |
| Retrieval accuracy in three languages (Docker) | `uv run python -m scripts.evaluate_retrieval` |
| Check the corpus against the FBR PDFs | `uv run python -m scripts.verify_corpus <folder with the PDFs>` |
| GLiNER fine-tuning: dataset, baseline, Colab bundle | see `backend/training/README.md` |
| Re-record OCR snapshots | `uv run python -m scripts.record_ocr_snapshots` |

Frontend (`cd frontend`):

| Purpose | Command |
|---|---|
| Unit tests and coverage | `pnpm test:coverage` |
| End-to-end (starts the API and frontend itself; needs the compose stores, MailHog and the worker, and migrations applied) | `pnpm test:e2e` |
| Lint, format, types | `pnpm lint && pnpm format:check && pnpm typecheck` |
| Regenerate API types | `pnpm gen:api` (after exporting OpenAPI) |

Pre-commit runs everything above on each commit: `cd backend && uv run pre-commit install`.

## Architecture in one paragraph

`frontend → api (gateway) → application services | orchestration graphs → services → interfaces ← infrastructure → stores`.

- Services never import each other.
- Services reach stores only through the `interfaces/` protocols.
- `domain/` imports nothing.

These rules are enforced by **import-linter** (9 contracts in `backend/pyproject.toml`) and, on the frontend, by **eslint-plugin-boundaries** (a feature never imports another feature). A violation fails pre-commit and CI.

## Repository layout

```
backend/   FastAPI app (src/finbot), tests, Alembic, scripts, demo fixtures, curated tax-law corpus
frontend/  React 18 + Vite + TypeScript (strict) SPA, Vitest, Playwright
docs/      decisions log
.github/   CI pipeline
```
