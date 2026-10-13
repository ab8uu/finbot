# Decisions log

Each entry records a choice the brief or the SRS did not fix, or a place where the two were reconciled, with its reason. Newest first within each milestone.

## M2 — Document ingestion: UC-04, UC-05, UC-06 (2026-10-13)

### Choices approved before building

| Choice | Reason |
|---|---|
| **Encrypted files on a filesystem volume, behind `IBlobStore`** | Shared by the API and the worker. Object storage can replace it without any caller changing. |
| **Salary certificates only** | This is the demo document. Anything else is rejected as `unsupported_document_type`, and the extractor is organised so more types can plug in later. |
| **The real models run in CI, with cached weights** | The masking guarantee is proved on the real GLiNER, not on a fake. Weights are cached between runs. |
| **Review threshold 0.85** | Configurable (`FINBOT_EXTRACTION_CONFIDENCE_THRESHOLD`). |

### Models, as measured on our fixtures

| Component | Choice | Why |
|---|---|---|
| OCR detection and Latin recognition | PaddleOCR `PP-OCRv6_medium_det` / `PP-OCRv6_medium_rec` | The lighter "mobile" recogniser misread the IBAN; the medium one read every value correctly. |
| Urdu recognition | `arabic_PP-OCRv5_mobile_rec` | Covers Urdu. Every line goes through it first; the slower Latin model reads only lines with no Arabic script. Certificates mix scripts, so the user is never asked for a language. |
| PaddlePaddle | pinned `<3.3` | 3.3 breaks oneDNN for these models, and without oneDNN a page took about 95 s against UC-04's 30 s. With 3.2 and oneDNN it takes 16–28 s on a laptop CPU. If a CPU cannot run a oneDNN kernel, the engine rebuilds without oneDNN once and stays on that path. |
| PII detection | GLiNER `urchade/gliner_multi_pii-v1`, **plus** patterns for CNIC, NTN, IBAN, phone and email | GLiNER found every identifier in all three languages, but sometimes with the wrong type and scores as low as 0.46. Fixed-shape identifiers are therefore also matched by pattern, and a masked copy in which any pattern still matches fails the run. |
| Model weights | loaded from the local cache only (`local_files_only`) | Masking must never reach the network. Downloading is a separate step (`python -m finbot.jobs.prepare_models`), run by CI and by a one-shot compose service before the worker starts. An environment variable was not enough, because `huggingface_hub` reads it once, at import. |

### Reconciling the SRS and the brief

- **When a bad file is rejected.** The state machine (SRS Fig. 4.20) rejects "unsupported type, failed quality check", while UC-04 E1.2 rejects a bad file "with a reason". Resolved by cost:
  - Checks that are cheap and need no model (size, real file type by signature, that it opens, at most 5 pages, consent) answer at once with 413, 422 or 403, and **nothing is stored**.
  - Scan quality and document type need the page rendered or read, so they happen in the pipeline, and the document enters **Rejected** with the reason shown to the owner.
- **Pipeline order.** OCR → masking → classification → extraction, exactly as brief §8. Extraction reads the raw text in memory. The raw text and the decrypted file exist only in the worker's memory during one run; what is stored is the masked copy (encrypted), the protected field values and the encrypted original.
- **UC-06 A3.7, "no partial confirmation is stored".** Corrections are not saved one by one. A value can be checked against the rules as often as needed (`POST /field-checks`, nothing saved); confirming the record (`POST /confirmation`) saves every correction and the confirmation in one transaction.
- **Discard keeps the row, as brief §7 requires, and also deletes the extracted fields.** Their values are the user's content: names are encrypted and would be unreadable anyway, and keeping identifier digests would keep a matchable trace of someone who chose to discard.

### Construction choices

| Choice | Reason |
|---|---|
| **Uploads are the raw request body, not multipart** | Starlette spools multipart uploads over 1 MB to a temporary file, which would put the plaintext document on disk; the brief forbids that. The body streams into memory, and the 10 MB limit is enforced while reading. |
| **Field confidence = recognition × location × legibility** | OCR scores are overconfident on damaged regions: the demo's smudged total reads at 1.00. Legibility compares the paper brightness behind the value with the page's (clean regions are about 1.0, the smudge about 0.66). The smudged total scores 0.48 and is the only flagged field on the English and Roman Urdu scans. |
| **Scan quality thresholds come from the fixtures** | Sharpness (variance of the Laplacian) ≥ 20, where clean scans measure 280–410 and blurred copies about 2.5. Short side ≥ 700 px; contrast ≥ 25. |
| **Identifiers are stored as an HMAC digest plus the last four characters; names are encrypted with the document's key** | Brief §8. CHECK constraints make it impossible to write readable text into an identifier or name field. The owner sees `•••• 92-5`; correcting an identifier means typing the full number. |
| **Envelope encryption: AES-256-GCM** | Each ciphertext carries a version byte and is bound to its document and part, so a ciphertext cannot be moved onto another document. Losing `FINBOT_DOCUMENT_MASTER_KEY` makes every document unreadable, so it must be backed up. |
| **Every state change commits as it happens** | The owner's status poll shows real progress, and a document discarded mid-run refuses the next transition. |
| **The `jobs` table drives retries, not ARQ** | Each run counts an attempt; OCR, masking and unexpected failures are retried until the third attempt, then the document is rejected with the reason. An unexpected crash becomes `processing_failed`, so a document is never left "processing" forever. ARQ is allowed more tries than the runner, so the runner always decides. |
| **ARQ job id = our job id, plus a sweep every minute** | Re-enqueuing a job ARQ already holds is ignored, so the sweep safely re-queues jobs whose enqueue was lost (queued > 2 min) or whose worker died (running > 15 min). An upload succeeds even when Redis is down. |
| **Consent withdrawal destroys keys first, then files** | Dropping a document's wrapped key makes its content unrecoverable inside the withdrawal transaction; deleting the encrypted files afterwards is best effort. |

### Baseline for fine-tuning (pretrained models, `docs/evaluation/m2-baseline.json`)

| Language | Field accuracy | PII recall (certificate) | PII recall (samples) | OCR s/page |
|---|---|---|---|---|
| English | 49/49 | 100% | 100% | 27.6 |
| Urdu | 43/46 | 100% | 100% | 15.8 |
| Roman Urdu | 49/49 | 100% | 100% | 28.4 |

- **The Urdu misses** are the employer NTN, the tax-year line and the issue date: lines the OCR could not read, which the review screen asks the user for.
- **Extra masks:** 2–3 spans per certificate are masked beyond the known identifiers. They are the employer's address, stamp noise, the employee number and a Roman Urdu signatory label. Over-masking only hides text from outbound calls, so it is the safe failure.
- **Caution:** the fixtures are few, so these numbers describe the demo set, not general accuracy. The fine-tuning comparison will use a separate, held-out synthetic set.

### Defects the M2 tests caught (and fixes)

- **A negative amount was accepted.** The Pakistani "/-" suffix was stripped from both ends of the value.
- **A column header counted as the document's title.** "Gross Salary" made a bank statement look like a salary certificate; a certificate must now call itself one.
- **English tax figures landed under Net.** The numbers are right-aligned under centred headers; a full row is now mapped by order and a partial row by right edges.
- **Correct Urdu amounts were flagged** because their column header was read noisily; a full row no longer inherits header noise.
- **OCR failed on CI's CPUs** under oneDNN; the engine now falls back once.
- **A test fixture's raw bytes became its test id,** an environment variable too long for Windows.

### Known limits at the end of M2

- **OCR time is close to UC-04's 30 s per page on a laptop CPU, and slower on CI.** A GPU or the mobile detector would cut it, at some cost in accuracy.
- **The no-PII-leaves test runs on the masker today,** in all three languages, on sample texts and on the OCR'd certificates. M2 makes no outbound calls; when M4 and M5 add the embedding and language-model clients, the same assertion is repeated with a spy on each client, as brief §9 requires.
- **GLiNER fine-tuning on Colab** is next, once the SRS update lands; the baseline above is its comparison point.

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
