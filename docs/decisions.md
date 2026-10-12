# Decisions log

Each entry records a choice the brief or the SRS did not fix, or a place where the two were reconciled, with its reason. Newest first within each milestone.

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
