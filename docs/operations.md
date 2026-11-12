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

The Locust load test (`backend/scripts/load_test.py`) drives signed-in users through the pages the UI polls. On a laptop, with one API process:

| Concurrent users | Requests/s | Failures | Median | p95 | p99 |
|---|---|---|---|---|---|
| 50 | 20 | 0 | 15 ms | 20 ms | 49 ms |
| 200 | 80 | 0 | 18 ms | 120 ms | 310 ms |

The API is stateless, so add processes or replicas before it saturates. Each document, import, run and question is a job, and the worker runs them one at a time per process. Under load, scale workers, each needing about 5 GB of RAM.

## Demo account

```bash
FINBOT_DEMO_PASSWORD=... uv run python -m scripts.seed_demo     # from backend/
```

The seed creates a confirmed demo user. It then puts three documents (salary certificate, withholding certificate, invoice) through the real pipeline, imports the bank export and runs one reconciliation. Running it again does nothing.

## Accessibility

`frontend/tests/e2e/accessibility.spec.ts` runs axe-core on every main page against WCAG 2.1 A and AA. On 2026-11-12 there were no violations. Automated checks catch only part of what a screen-reader user meets, so test new pages by keyboard as well.
