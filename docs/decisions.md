# Decisions log

Each entry records a choice the brief or the SRS did not fix, or a place where the two were reconciled, with its reason. Newest first within each milestone.

## M1 — Accounts: UC-01, UC-02, UC-03 (2026-10-12)

### Choices approved before building

| Choice | Reason |
|---|---|
| **`bcrypt` directly, not passlib** | passlib is unmaintained and crashes on bcrypt 5. Cost 12 in production, 4 in tests. Passwords over 72 bytes are refused by the policy rather than silently truncated. |
| **PyJWT, HS256, 15-minute access tokens** | Short-lived and stateless. Every authenticated request reloads the user from PostgreSQL, so a confirmed email, a consent change or a deleted account takes effect immediately even though the token itself cannot be revoked. |
| **UC-03 "contact details" = name and email** | Changing the email needs the current password, sends a confirmation link to the new address and a notice to the old one, and marks the account unconfirmed until the link is used. |
| **Refresh token in an httpOnly, SameSite=Strict cookie scoped to `/api/v1/auth`** | JavaScript can never read it and other sites can never make the browser send it. The access token is kept in memory only; a reload restores the session from the cookie. The cookie is `Secure` everywhere except the local http stacks, which set `FINBOT_REFRESH_COOKIE_SECURE=false`. |

### Security behaviour

- **Account existence is never revealed.** Registration and reset requests always answer 202 with no body. Registration hashes the password on both paths, so a known address costs the same bcrypt work as a new one. A reset request for a known address does one extra database write; that difference is a few milliseconds, well inside network jitter, and the email itself is sent later by the worker. A failed sign-in is one 401 whether the email is unknown, the password is wrong or the account is locked (UC-02 E1.3), and every path spends one bcrypt verification. The real reason goes only to the audit log.
- **Refresh tokens rotate, and reuse ends every session.** A rotated token can only be presented again if it was copied, so its reuse revokes all of the user's sessions. The browser shares one renewal between concurrent requests for exactly this reason. Two tabs renewing at the same instant can still collide; they then sign in again, which is the safe failure.
- **Emailed links carry their token in the URL fragment** (`#token=...`), which browsers never send to a server, and the pages remove it from the address bar once read. Only SHA-256 hashes of tokens are stored. A newer link of the same kind retires older ones.
- **Five consecutive failures lock an account for 15 minutes**, and each client address may make 20 attempts per 10 minutes on every throttled endpoint (Redis, fixed window, keys hashed). If Redis is down the limiter fails closed with 503 instead of silently turning protection off.
- **No email address, name, password or token reaches the logs.** The email job logs only the message kind and attempt; SMTP errors are re-raised without their message; ARQ's own logger, which prints job arguments, is held at WARNING. A test drives every account flow and searches the captured logs for each secret.
- **Unconfirmed accounts may sign in (UC-02 A3.3)** but may not grant consent, so they reach nothing that processes financial data. They can still fix a mistyped email, change their password and ask for a new confirmation link.

### Construction choices

| Choice | Reason |
|---|---|
| **Email is sent by the worker, not the API** | The API enqueues an ARQ job (about a millisecond), so SMTP latency or failure never changes a response or its timing. Delivery retries five times with linear back-off. Email jobs are fire-and-forget, so they have no row in the `jobs` table, which tracks user-visible work (M2 onward). |
| **Plain-text email** | Renders identically everywhere and cannot hide where a link really goes. |
| **Sender address `no-reply@example.com` by default** | The email validator used by fastapi-mail rejects reserved domains such as `.test`. |
| **An unusable email link is 422, not 400** | The request is well-formed; the token it carries cannot be acted on. That is the same class as any refused value, and it keeps 400 for bodies that are not JSON at all. |
| **Every problem response is documented as `application/problem+json`** | The contract tests check every status an endpoint returns against its schema, and now fuzz the real services over in-memory stores. Business-rule refusals (password policy, reserved email domains) are legitimate 422s for schema-valid input, which `backend/schemathesis.toml` records. |
| **A 405 lists every method of the path** | FastAPI registers one route per method, and Starlette listed only the first route's methods (`GET /profile` hid `PATCH`). Found by Schemathesis. |
| **Zod schemas typed against the generated API types** | Rather than adding a second code generator, each request schema is checked at compile time against the type `openapi-typescript` generates, so a backend change that breaks a form fails `tsc`. |
| **Bandit B105 skipped globally** | It flags every constant whose name contains `token` or `password` (email kinds, URL paths, the OAuth `bearer` type). Ruff's S105 still runs, with targeted `noqa` comments, so real hard-coded secrets are still caught. |
| **Integration tests run in the same CI job as unit tests** | Coverage is measured over both together; measured apart, infrastructure code looked untested. |

### Defects the M1 tests caught (and fixes)

- **A failing migration leaked a database socket**, which was garbage-collected during a later, unrelated test. `env.py` now disposes its engine in a `finally`.
- **arq's `Worker.close()` cannot run cleanly in tests.** It calls redis-py's deprecated `close()`, and on Windows it first raises `SIGUSR1`, which does not exist there. Either way shutdown aborted and leaked connections. The test now releases the worker's Redis pool directly; the production worker runs in Linux containers.
- **The 405 `Allow` header was incomplete** (see above).
- **React's development double-mount would have spent a single-use confirmation link twice.** The page guards the call, and a test renders it under `StrictMode`.

### Known limits at the end of M1

- **Throttling keys on the client address the API sees.** Behind a reverse proxy that is the proxy's address, so a deployment must pass the real client address through (for example uvicorn's `--proxy-headers` with a trusted proxy list).

## M0 — Foundation (2026-10-12)

### SRS and brief conflicts raised before building (resolved by the team)

The brief says that where it and the SRS disagree, the SRS wins and the conflict is raised. These were raised and resolved by updating **both** documents, so they now agree:

1. **`tax_queries` was missing UC-10 / UC-12 fields.** Added `outcome`, `effective_date`, `effective_date_source` and `retrieval_mode` (brief §7, SRS Fig 4.14).
2. **UC-06 step 4 needs the source region.** Added `extracted_fields.source_region` (nullable, which covers UC-06 E2.4).
3. **UC-07 optional fields, row counts and rejected rows.** Added `transaction_records.counterparty` and `reference`, plus `transaction_imports.accepted_count`, `rejected_count` and `rejected_rows`.
4. **UC-11 E3.3 rule self-check.** Specified in brief §11 M5: worked cases live in each rule file and are checked at startup, and a failing version is blocked.
5. **SRS-internal contradictions:**
   - Fig 4.10 and Fig 4.11 had masking before OCR and extraction from masked text.
   - Fig 4.4 showed case creation (UC-18).
   - Several "Related Requirements" cells cited IDs that do not exist.

   All were corrected in the SRS.

### Tax rates: TY2026 vs TY2027 verified against the official text

The brief asked us to confirm that salaried slabs differ between TY2026 and TY2027 before relying on them. They were checked against the **FBR consolidated Income Tax Ordinance** PDFs, version 31.07.2025 and version 30.06.2026. The 2026 version footnotes the table it replaced, which matches the 2025 version. The table is First Schedule, Part I, Division I, clause (2).

- **TY2026** (Finance Act 2025): 0 / 1% / 6,000 + 11% / 116,000 + 23% / 346,000 + 30% / 616,000 + 35% above Rs 4.1m.
- **TY2027** (Finance Act 2026): identical up to Rs 2.2m, then 116,000 + 20% / 316,000 + 25% / 541,000 + 29% / 976,000 + 32% / 1,424,000 + 35% above Rs 7m.

**Consequence:** the brief's TY2026/TY2027 pair is valid for the demo, but **only for income above Rs 2.2m**. The demo salary is Rs 3.6m, which gives Rs 466,000 under TY2026 and Rs 416,000 under TY2027. These hand-derived figures are stored in `backend/tests/fixtures/demo/manifest.json` as the M5 oracle.

**Citation note:** the clause is numbered **(2)** in both consolidations. Any earlier reference to "(1A)" for salaried rates should be read as clause (2).

### Construction choices

| Choice | Reason |
|---|---|
| **uv**, not Poetry | Already installed, fast, lockfile-first. The brief allows either. |
| **Python 3.12** (brief minimum 3.11) | Most reliable wheels for the ML stack added in M2–M4. |
| **TypeScript pinned to 5.x** | `pnpm add` resolved TS 7. The brief specifies 5.x, and typescript-eslint builds on the TS 5 compiler API. |
| **Dependencies added per milestone** | M0 pins only what M0 uses. Unused pins add audit noise and false confidence. |
| **`httpx2` as a dev dependency** | The current Starlette `TestClient` deprecates `httpx` in favour of it. Warnings are errors in our test config. |
| **Two ignored warnings** | Both are deprecations raised inside testcontainers itself: `@wait_container_is_ready` at import, and `wait_for_logs` in its Qdrant and Neo4j wait logic. Only those exact messages are ignored; every other warning is still an error. |
| **Extra import-linter contract: application → infrastructure forbidden** | Brief §6 rule 1 (depend on interfaces) applied to application services, not just domain services. |
| **Extra contract: config read only at composition roots** | Brief §6 rule 2 ("never read configuration directly"), made mechanical. |
| **ARQ worker has one heartbeat cron in M0** | ARQ refuses to start with nothing registered. The heartbeat is a liveness signal, not a feature. |
| **Readiness returns 503 with a full body** | Orchestrators and the UI both need to know *which* store is down. |

### Defects the M0 tests caught (and fixes)

- **Request URLs with query strings were being logged.** `httpx`/`httpcore` and uvicorn's access log both did it. The fix quiets those loggers and replaces the access log with the gateway's `request_completed` event, which omits query strings.
- **Exception messages could reach logs.** `logger.exception` renders the message, which can carry user data. Unhandled errors now log only the type and frame locations (`describe_stack`).
- **405 problem responses dropped the `Allow` header** (found by Schemathesis, RFC 9110).
- **The frontend boundary rule was silently checking nothing.** It lacked a TypeScript-aware resolver. It is now verified with planted violations.
- **The Urdu certificate reversed IDs and dates in right-to-left lines.** An NTN rendered as `7-0912345`. Fixed with `<bdi>` and Unicode isolates. That would otherwise have corrupted the extraction ground truth.

### Known limits at the end of M0

- **Docker on the development machine needs WSL 2.** Until it is installed, the integration suite skips locally. In CI it can only fail, never skip, and runs on every push.
- **The Urdu fixture renders in Segoe UI (Naskh-style), not Nastaliq.** Installing `Noto Nastaliq Urdu` and regenerating gives the harder Nastaliq variant.
- **CI is written but has not run yet.** It needs a GitHub remote.
