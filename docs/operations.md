# Operating FinBot

This guide is for whoever runs FinBot: setting it up, keeping it healthy, backing it up and getting it back after a failure. Setup for development is in the [README](../README.md); every decision referred to here is explained in [decisions.md](decisions.md).

## What runs where

| Service | Holds | If it is lost |
|---|---|---|
| `postgres` | Accounts, documents' extracted fields, imported records, runs, findings, questions, the audit log | **Restore from backup.** |
| `blob-data` volume | Uploaded documents and record files, each encrypted under its own data key | **Restore from backup.** |
| `qdrant`, `neo4j` | The knowledge base (law text and its links) | Rebuild: `docker compose run --rm publish-knowledge-base`. Ids are deterministic, so stored citations still resolve. |
| `redis` | Job queue, rate limits, the email outbox | Nothing durable. Queued jobs are recovered from PostgreSQL by the worker's sweep. |
| `api` | Nothing (stateless) | Restart; scale horizontally behind Caddy (NFR-07). |
| `worker` | Model weights in its caches (about 5 GB of RAM in use) | Restart; it reloads the models. |
| `caddy` | TLS certificates | Reissued automatically. |

Only Caddy is published to the network (ports 80 and 443). The stores, the API and the worker listen on the internal compose network, and the stores' development ports are bound to `127.0.0.1`.

## Secrets

All secrets live in the root `.env`, which git ignores. **Back these up separately from the data**, in a password manager or secret store. A backup without them cannot be decrypted:

- `FINBOT_DOCUMENT_MASTER_KEY` wraps every document's data key. If it is lost, every document and record file is unreadable.
- `FINBOT_IDENTIFIER_HMAC_KEY` digests CNICs, NTNs and IBANs. If it is lost, exact identifier matching stops working for everything stored so far.
- `FINBOT_JWT_SECRET` signs sessions. Changing it signs everyone out, and nothing else.
- `FINBOT_ANTHROPIC_API_KEY` is the Claude key. FinBot stops calling the model at `FINBOT_LLM_BUDGET_USD`.

The secret scan (`.gitleaks.toml`, run in CI over the full history) fails the build if a secret is committed.

## Backups

```bash
deploy/backup.sh                 # writes backups/finbot-<UTC stamp>/
deploy/backup-drill.sh           # proves the newest kind of backup restores
```

- A backup is a PostgreSQL custom-format dump, the blob archive, a manifest (with the Alembic revision and git commit) and SHA-256 checksums.
- Schedule `backup.sh` daily and keep at least 14 days, plus one copy off the machine.
- Run `backup-drill.sh` weekly. It restores into a scratch database and compares every table's row count with the live one, and it touches no live data.
- On 2026-11-12 the drill passed: 22 tables with identical counts, 29 blob files.

### Restoring

1. Stop the writers: `docker compose stop api worker`.
2. `deploy/restore.sh backups/finbot-<stamp>`. It verifies the checksums before it replaces anything.
3. Rebuild the knowledge base: `docker compose run --rm publish-knowledge-base`.
4. Make sure `.env` has the **same** master and identifier keys as when the backup was made.
5. `docker compose up -d api worker`, then check `/api/v1/health/ready`.

Restoring a database older than the code: run `alembic upgrade head` (the `migrate` service) before starting the API.

## Monitoring

```bash
docker compose --profile monitoring up -d     # Prometheus on http://127.0.0.1:9090
```

- The API serves `/metrics` and the worker serves its own on port 9100. Neither is reachable from outside: Caddy routes only `/api/*`.
- Labels are route templates, methods, status codes, job names, outcomes and model ids. They never carry ids, query strings or text.
- Health endpoints: `/api/v1/health/live` (the process is up) and `/api/v1/health/ready` (every store answers, with a 503 that names the one that does not).

| Alert | Fires when | First thing to check |
|---|---|---|
| `FinBotApiDown` | No scrape for 2 min | `docker compose logs api`; readiness names a down store |
| `FinBotWorkerDown` | No scrape for 5 min | Worker memory (it needs about 5 GB), `docker compose logs worker` |
| `FinBotServerErrors` | More than 2% of requests return 5xx for 10 min | Logs for `request_failed` with a correlation id |
| `FinBotJobsGivingUp` | More than 3 jobs fail after every retry in an hour | The `jobs` table's `last_error`; the model or a store being down |
| `FinBotAnswersSlow` | The median tax question takes over 20 s for 30 min | Model latency. The team accepts a slower tail for quality, so this is the median only |
| `FinBotModelCreditLow` | 85% of the model budget spent | `docs/credit-usage.md`; raise `FINBOT_LLM_BUDGET_USD` only with new credit |

Logs are structured JSON on stdout. Every request carries an `X-Correlation-ID`, which is also on the user's error message ("Reference: …"); search the logs for it. Logs never hold personal data, and a test enforces it.

## Security checks

These run in CI on every push:

- `bandit` and `pip-audit` (backend);
- `pnpm audit --prod` (frontend, high and critical);
- gitleaks (secrets, full history);
- Trivy on both images (high and critical with a fix available).

When an advisory has no fix in the direct dependency yet, pin the fixed transitive version: `frontend/pnpm-workspace.yaml` under `overrides`, or the backend's `pyproject.toml`.

## Capacity

The Locust load test (`backend/scripts/load_test.py`) drives signed-in users through the pages the UI polls: the chat list, opening a chat (its questions and attachments), documents, imports, reconciliation runs, profile and calculation types. Each simulated user makes a request every 1-3 seconds, far more often than a person reading answers, so one simulated user stands for several real ones. Questions and calculations are left out: they call the language model, and the test must not spend Claude credit. It is run against an API with no Claude key at all (`FINBOT_ANTHROPIC_API_KEY` unset), so it cannot.

Run on 2026-11-29 on one 12-core Windows laptop that also ran the databases, the worker and Locust itself (90 s per step, `docs/evaluation/load-*.csv`):

| API setup | Concurrent users | Requests/s | Failed | Median | p95 |
|---|---|---|---|---|---|
| 1 process (the Dockerfile default) | 250 | 79 | 0.04% | 800 ms | 2.4 s |
| 1 process | 500 | 79 | 0.01% | 2.6 s | 10 s |
| 1 process | 1,000 | 57 | 5% | 9.4 s | 32 s |
| 6 processes, pools 5+5 | 250 | 95 | 0.1% | 280 ms | 1.5 s |
| 6 processes, pools 5+5 | 500 | 144 | 0.3% | 1.0 s | 2.6 s |
| 6 processes, pools 5+5 | 1,000 | 154 | 0.4% | 3.6 s | 7.0 s |
| 6 processes, pools 5+5 | 2,000 | 146 | 0.1% | 9.9 s | 17 s |

What it shows:

- **One API process tops out near 80 requests a second**; after that requests queue and wait. Production therefore runs several (`FINBOT_API_PROCESSES`, default 4; uvicorn reads it as `WEB_CONCURRENCY`).
- **Database connections are the next limit.** Each process holds up to `FINBOT_DB_POOL_SIZE + FINBOT_DB_POOL_MAX_OVERFLOW` connections and PostgreSQL allows 100. Six processes at the old fixed 10+10 asked for 120 and PostgreSQL refused the rest ("too many clients": 4-55% of requests failed, worse as users grew). Keep processes x (pool + overflow) below about 80, leaving room for the worker and maintenance.
- **With both set, failures stay under 0.5%**, and those were the laptop's own network stack dropping local connections, not errors from FinBot. Throughput levelled off near 150 requests a second because the one machine ran everything; on a server the API, the database and the load generator are not competing for the same cores.
- **In real use**, people send a request every 10-30 seconds while they read, not every 2. At 150 requests a second that is roughly 1,500-4,500 people active at the same moment, and many times that registered. Beyond that, add API replicas behind Caddy (the API is stateless) and move PostgreSQL to its own machine or a connection pooler such as PgBouncer.
- **Answers are a separate limit.** Each question is a job the worker runs one at a time per process, and the language model takes seconds per answer, so a burst of questions queues there long before the API is busy. Scale workers (about 5 GB of RAM each) for that.

## Demo account

```bash
FINBOT_DEMO_PASSWORD=... uv run python -m scripts.seed_demo     # from backend/
```

The seed creates a confirmed demo user. It then puts three documents (salary certificate, withholding certificate, invoice) through the real pipeline, imports the bank export and runs one reconciliation. Running it again does nothing.

## Accessibility

`frontend/tests/e2e/accessibility.spec.ts` runs axe-core on every main page against WCAG 2.1 A and AA. On 2026-11-12 there were no violations. Automated checks catch only part of what a screen-reader user meets, so test new pages by keyboard as well.
