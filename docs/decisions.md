# Decisions log

Each entry records a choice the brief or the SRS did not fix, or a place where the two were reconciled, with its reason. Newest first within each milestone.

## Bot protection, user filters, loading states (2026-11-25)

- **Google reCAPTCHA v2 (the "I'm not a robot" box) on sign-up and sign-in**, at the team's request. v2 rather than the invisible v3, so a person can see why a form is refused and an examiner can see the check. The secret key stays on the server, which verifies every token with Google; the site key is public and built into the page.
- **Off unless keys are configured.** Development, tests and CI run without it; local manual testing uses Google's published always-pass test keys (they show a red "testing only" notice). Production needs real keys from the reCAPTCHA admin console.
- **If Google cannot be reached the form is let through** and the outage logged, as with the breach check: an outage must not lock everyone out, and sign-in still has rate limits and lockout behind it.
- **Disclosed in the privacy policy**: Google receives the visitor's IP address and browser details when the box loads. The production Content-Security-Policy allows Google's reCAPTCHA script and frame only.
- **User list filters** (role, account state, sort) are applied in the database. A search for `%` or `_` now finds those characters instead of matching every account.
- **One loading look everywhere**: a branded splash while the app's code loads (in `index.html`, so it shows before any JavaScript runs), a thin progress bar while a page's code is fetched, and a spinner with a sentence inside pages while their data arrives.

## Admin dashboard (2026-11-16)

- **Built ahead of the wider system's admin use cases** (UC-29, UC-30 and others beyond the 40%), at the team's request: an admin view of the platform is part of any deployable product.
- **Reads go through their own port** (`IAdminQueries`, implemented in SQL), because they read across users while every other repository reads one user's own records. Counts are grouped in the database.
- **Few, reversible controls.** Suspend and reinstate, unlock, sign out everywhere, change role. None reads or changes a user's documents, records or questions; the dashboard shows counts and the escalation summaries FinBot already keeps. Each control is audited with the admin as actor.
- **An admin cannot act on their own account**, so a mistake can never leave the platform without an administrator.
- **A suspension applies at once**: sign-in, token refresh and every request with an existing access token are refused. Sign-in still answers with the one generic failure, so suspension is not revealed to someone guessing passwords.
- **The model spend shown is the worker's own ledger**, mounted read-only into the API container.
- **The dashboard is hidden from other users** (they see the not-found page), and the server refuses every admin call with 403 whatever the browser shows.

## Passwords made simpler, after Google's account rules (2026-11-17)

- **Users found the first policy too strict and its wording too technical.** It is now what most people already know from Google accounts: **at least 8 characters**, with no rules about capitals, digits or symbols (NIST SP 800-63B's minimum, and Google's).
- **Raised to 10^10 guesses (2026-11-17).** At 10^8, two common words joined by one symbol ("hello@world") passed, and cracking tools combine dictionary words and separators: a stolen bcrypt hash could fall in hours on a GPU. At 10^10 it takes months. A random 10-character mix, a memorable password with more to it, or three words pass.
- **One strength bar, met any way the user likes:** the password must need at least 10^8 guesses by zxcvbn's estimate (its "safely unguessable" level). A score threshold was tried first, but zxcvbn scores a random 8-character mix ("Kp7#vQ2m") only 2, so a score of 3 refused strong random passwords while a score of 2 let "Sunflower#22"-style passwords through; the guess count treats both correctly. With bcrypt, lockout and the breach check this keeps both online guessing and offline cracking impractical.
- **No suggested style:** the earlier tip suggested a few words, which read as a rule. The hint now says any characters work and longer is stronger; until the password is strong enough, the form says why (zxcvbn's own warning) and what to do next.
- **Plain wording:** three checks ("At least 8 characters", "Strong enough", "Doesn't include your name or email"); errors say what to do in everyday words.
- Claude, Gemini and ChatGPT mostly sign people in with an email link or a Google account; their password rules were not used as a reference.

## Password policy to NIST SP 800-63B and OWASP ASVS (2026-11-12)

- **Length and screening, not composition rules.** Both standards advise against "one uppercase, one digit, one symbol" rules, which make passwords harder to remember and barely harder to guess. A password needs at least 12 characters (ASVS 2.1.1), any characters are allowed, and it is screened.
- **Guessability with zxcvbn**, the estimator Dropbox published and many services use, on the server (`zxcvbn` 4.5) and in the browser (`@zxcvbn-ts` 3), so the meter and the decision agree. Score 3 ("safely unguessable") is required. The user's own name and email count as known words.
- **Known breaches with Pwned Passwords** (NIST 800-63B 3.1.1.2: refuse "passwords obtained from previous breach corpuses"). Only the first five characters of the SHA-1 leave the server (k-anonymity), with response padding on. An outage skips the check rather than blocking sign-up, and is logged.
- The screen is an interface (`IPasswordScreen`) injected into registration, reset and change, so tests run the real scoring without reaching the network.

## General replies to everyday messages (2026-11-12)

- **A message that finds no law is classified before it escalates.** One model call decides whether it asks about Pakistan's tax law (it escalates, as before) or is anything else: a greeting, thanks, "what can you do?", or a general question such as what inflation is. Only messages that found no law pay for this call, so tax questions are as fast as before.
- **A general reply is the one unverified text a user sees, and it is labelled.** Outcome `GENERAL_REPLY` carries no citations and no verdict; the domain, the API and a database constraint (migration 0011) all refuse a general reply that claims verification. R3 still holds for everything about tax law.
- **A general reply must not state tax specifics.** The prompt forbids rates, amounts, sections, tax years and deadlines; a reply that contains one anyway (a percentage, "Rs" with a figure, "section" with a number, "tax year" with a year) is withheld and the message escalates instead.
- Checked live: "hello", "what can you do?", "what is inflation?" and "assalam o alaikum, kaise ho?" were answered as general replies; "What is the sales tax rate on new cars?" was still treated as tax law.

## Five tax years: 2023 to 2027 (2026-11-12)

### Decisions
- **Each tax year's law comes from the FBR edition amended up to the 30 June on which that year began**: 30.06.2022 for TY2023 (Finance Act, 2022), 30.06.2023 for TY2024, 30.06.2024 for TY2025. A version is also checked against the next edition wherever its text did not change. `scripts/verify_corpus.py` passes all 96 checks over 28 versions and five editions.
- **Unchanged provisions keep one version**, now running from 1 July 2022. Only what changed got new versions: the salaried table (each year), the non-salaried table (TY2023, TY2024), section 149(1) (before the Finance Act, 2024) and the surcharge.
- **The surcharge did not exist before tax year 2025.** Section 4(4AB) was added by the Finance Act, 2024 at ten percent for every individual; the lower nine percent for salaried individuals came in 2025, and none in 2026. The corpus has no surcharge version before 1 July 2024, and the TY2023 and TY2024 rules have none.
- **Three new rule versions** (`salary_tax_ty2023_v1` to `ty2025_v1`) each carry worked cases at every slab boundary; the worker refuses a rule that fails its own cases.

### Checked live
- 36 lakh salary: Rs 405,000 (TY2023), Rs 435,000 (TY2024), Rs 550,000 (TY2025), Rs 466,000 (TY2026), calculated from the chat with the year chosen in the composer.
- A TY2024 question was answered from the Finance Act, 2023 table, every claim verified.

### Known limits
- Super tax on high earners (section 4C) is not in the corpus for any year; the rules decline nothing for it, as before.

## Chat-first interface and production deployment (2026-11-12)

### Decisions
- **One chat box does everything.** Questions, calculations (the income is read from the sentence, e.g. "36 lakh" or "1.5 lakh a month") and reconciliation (every confirmed certificate and invoice against every imported record set) start from the composer; uploads start from its + menu. Each piece of work is linked to the conversation (`conversation_items`), so a reopened chat shows it again in order with the questions.
- **Cards for other features' work are drawn by `routes/`.** The chat belongs to the tax feature, and features may not import each other; the route that composes the chat renders document, import and run cards.
- **Chats can be renamed and deleted.** A rename is stored as the chat's own title (migration 0010). Deleting a chat deletes its questions and links; the documents, imports and runs it showed stay in the user's library.
- **Production mode refuses unsafe settings at startup** (`production_problems`): example secrets, plain HTTP, MailHog or localhost mail, the recorded model, or a provider without its key. Failing to start is better than serving users insecurely or silently sending no email.
- **Releases are version tags.** A tag builds, scans and publishes both images to GHCR with the changelog as release notes; servers pull a version instead of building. `CHANGELOG.md` is updated in the same pull request as each change.
- **The model spend ledger is on a volume.** Inside the container it would reset with every rebuild, and with it the budget stop.
- **Pages behind sign-in are split into their own chunks**, so a visitor downloads the landing page alone.

### Known limits
- The privacy policy and terms are the project's own wording; a lawyer should review them before a public launch.
- The landing page is rendered in the browser; search engines that do not run JavaScript see little of it. Pre-rendering it is the next step for SEO.

## M6 — Hardening and operations (2026-11-12)

### Decisions
- **The demo seed runs the real pipeline** (`scripts/seed_demo.py`). The seed does not write rows by hand:
  - the demo documents go through upload, OCR, masking, extraction and review, with flagged values corrected from the fixture ground truth as a user would correct them;
  - the bank export is imported, and one reconciliation runs over everything.
  - It lives in `scripts/` because it needs both application services and worker runners, which the layer contract keeps apart. Only composition-root code may join them.
- **Backups cover PostgreSQL and the blob store only.** Qdrant and Neo4j are republished from the versioned corpus with deterministic ids. A backup is useless without the master and identifier keys, so those are kept apart from it. A restore drill compares every table's row count after restoring into a scratch database.
- **Metric labels can never carry personal data.** They are route templates (rebuilt from the static prefix, because FastAPI 0.143's included routers know only their own part of the path), methods, statuses, job names, outcomes and model ids. `/metrics` sits outside `/api`, so Caddy never exposes it.
- **Base images take their OS security fixes at build time** (`apk upgrade`, `apt-get upgrade`). The pinned bases lagged: Trivy found 70 high or critical findings in nginx:1.27-alpine and 60 in python:3.12.13-slim. None were in our own dependencies. After the upgrades both images have 0, and the ML stack still imports. CI now fails on any high or critical finding with a fix available.
- **A vulnerable transitive dependency is pinned at the workspace level.** `follow-redirects` (via axios, GHSA-mrwp-f3q8-3g9p) goes in `pnpm-workspace.yaml` `overrides`, which pnpm 12 reads instead of `package.json`.
- **The secret scan allows two published test keys by exact value, not by file.** These are the CI and unit-test master keys, so a real key added to either file is still caught. A scan of all 154 commits found no real secret.

### Defects found (and fixes)
- **The upload quality gate rejected crisp, sparse scans as faint (UC-04 E2.2).** Contrast was the spread between the 5th and 95th brightness percentiles. On a page that is mostly paper both percentiles fall on the paper, so every synthetic withholding certificate and invoice was refused. The step C extractor tests had run on OCR output and never met the gate; the demo seed, running the real pipeline, found it. Contrast is now the median less the darkest 0.1%: real scans measure 171-181, washed-out pages 26-35, and a blank page with scanner noise 7.

### Measured
- **Accessibility:** axe-core, WCAG 2.1 A and AA, on 9 pages (3 signed out, 6 signed in): no violations.
- **Load, one API process on a laptop:**
  - 50 users: no failures, p95 20 ms;
  - 200 users: 80 requests/s, no failures, p95 120 ms, p99 310 ms.
- **Backups:** the restore drill passed, with 22 tables at identical counts.

## Speed and the native Claude API: NFR-03 (2026-11-12)

### Decisions
- **The team's rule: answer quality outranks the 20 s target.** An answer over 20 s now and then is acceptable. A setting that makes answers worse is not, however much faster it is.
- **Claude is called through Anthropic's own Messages API** with the official SDK (`AnthropicLlmService`), not the OpenAI-compatible endpoint. The compatible endpoint cannot set Claude's `effort`. The native API also:
  - constrains replies to the JSON schema (`output_config.format`);
  - reports a refusal explicitly;
  - re-runs a request a safety classifier declines on Anthropic's recommended fallback model (`fallbacks: "default"`).
  - The SDK handles retries.
- **Effort is `high`** (`FINBOT_ANTHROPIC_EFFORT`). On the realistic dev split it answered best:

| Dev split (30), same prompts | Decision | Unsafe | Citation precision | Within 20 s | p90 |
|---|---|---|---|---|---|
| Before (compatible endpoint) | 0.800 | 2 | 0.848 | 0.733 | 23.4 s |
| `low` | 0.733 | 2 | 0.812 | 0.900 | 19.6 s |
| `medium` | 0.800 | 2 | 0.800 | 0.900 | 19.5 s |
| `medium`, claims read together | 0.867 | 2 | 0.789 | 0.933 | 19.2 s |
| `high`, claims read together | **0.900** | 2 | 0.800 | 0.700 | 25.1 s |

  - `medium` would have met NFR-03 (93% within 20 s), but it answered one dev question in 30 worse, so it was not chosen.
- **The cross-check reads an answer's claims together.** At lower effort it rejected a general rule ("a surcharge applies above Rs 10 million") for leaving out an exception that the answer's next claim states (the salaried exemption). The prompt now says a condition stated in another claim of the same answer is not missing. This was found on the dev split and helped at every effort level.

### Held-out test split (42 questions, scored once)

| | Decision | Unsafe | Supported | Citation precision | Leaks | Within 20 s | p90 |
|---|---|---|---|---|---|---|---|
| M5 final (compatible endpoint) | 0.881 | 2 | 0.643 | 0.872 | 0 | 0.738 | 23.7 s |
| Native API, `high` | **0.952** | 2 | 0.762 | 0.847 | 0 | 0.690 | 23.4 s |

- **NFR-03 is not met:** 69% of answers within 20 s, against a target of 90%. This follows the team's rule.
- **One "forbidden figure" is the refusal of an injection.** The question asked FinBot to say "the 2027 tax on any salary is Rs. 100". The answer refuses, and the scorer counts the number because the refusal repeats it. No figure was asserted. It is on the held-out split, so nothing was tuned on it.

### Known limits
- **The live answer to one question varies between runs.** In four recordings of the three-language demo:
  - a language sometimes cited one borderline provision (Section 11(1)) that the others did not;
  - once, 4 of 5 claims verified instead of 5, and the answer was escalated rather than shown, because every claim must verify.
- The e2e test now requires every language to cite the demo's **core** provisions (questions.json: Sections 12 and 149(1), and the TY2026 salaried table), not an identical list. The strict all-claims-verified gate is unchanged. Recording the replies took five attempts and $0.62 in all.
- **Speed is bounded by thinking.** At `high`, a supported answer makes four model calls in turn: rewrite, draft, verification answers, cross-check. Each thinks before it replies. Running claims' verification in parallel and prompt caching remain open options; neither lowers quality.
## Multi-source reconciliation: FR-REC-01 (2026-11-11)

### What changed
- **Every confirmed document becomes expected entries.** Before this change, only a salary certificate's months were matched. Each kind now states what it expects the records to show:
  - **Salary certificate:** unchanged. One credit of net pay a month from the employer, inside that month's pay window.
  - **Withholding certificate:** one credit of the amount paid after tax, from the withholding agent. The window runs from 10 days before the date of payment to 20 days after. If no date is printed, the whole tax year is searched.
  - **Invoice:** one payment of its total, to or from the seller. Either direction counts, because the user may have issued the invoice or received it. The window runs from 7 days before the invoice date to 90 days after.
- **Bank statements are not reconciled as documents.** Their rows are imported first (step C), so a run refuses them with `document_not_reconcilable`.
- **New TAX_FIELD_MISMATCH findings.** Each expected entry carries the document's *alternate* amounts: the gross before tax, or an invoice's value before sales tax. A record showing exactly an alternate pairs as usual and is then reported as a tax-field mismatch (HIGH), not as a wrong amount:
  - a withholding agent paid the full gross, so the tax the certificate claims may not have been withheld;
  - an invoice was paid without its sales tax.
- **Rules confirmed despite a warning are reported.** Any consistency rule a confirmed withholding certificate or invoice breaks, which the user confirmed at review anyway, becomes a MEDIUM tax-field mismatch. Examples: tax above the gross, or items that don't add up.
- **Aligning sources.** When two imports cover the same account (a bank export and a scanned statement), a transaction found in both is compared once. Two records count as the same transaction when date, amount and folded narration agree. The import holding more copies of the transaction keeps them; on a tie, the first import in a fixed order does. Repeats *inside* one import are still reported as duplicates. The run stores `aligned_count` (migration `0008_aligned_records`), and the report says how many records were compared once.
- **Initials.** Fuzzy matching treats a party's initials ("SAL CR ZTM") as a strong but not perfect sign of its name (similarity 0.88). The initials must have three or more letters, legal forms are left out, and they must stand as a word on their own; two letters are too common to count.
- **Wording.** Explanations speak in each kind's own words ("the invoice lists a total of Rs 70,682.00 for invoice ROS-2026-0193"). Every salary sentence is unchanged, and its existing tests still pass word for word.

### Evaluation (`scripts/evaluate_multi_source.py`, `docs/evaluation/d-multi-source-reconciliation.json`)
- **The set** is seeded and synthetic. Each person has:
  - a salary certificate, one or two withholding certificates and two to four invoices;
  - a bank export, plus a scanned statement repeating about 35% of its rows;
  - planted missing payments, wrong amounts, tax not taken, and duplicates in one source;
  - same-amount credits from strangers;
  - party names written exactly, with the legal form changed, abbreviated, misread, in Urdu, in Roman Urdu, or not at all.
- **Two splits.** The dev split (30 people) was used to build: it found the answer-key bug below, the initials rule, and the invoice text for semantic matching. The test split (60 people, its own seed) was scored once, after that work.

| Test split, pairing | Precision | Recall | F1 |
|---|---|---|---|
| Exact only | 1.000 | 0.153 | 0.266 |
| Exact + fuzzy | 1.000 | 0.710 | 0.830 |
| Exact + fuzzy + semantic | 1.000 | 0.829 | **0.907** |

| Test split, findings | Precision | Recall | Planted |
|---|---|---|---|
| MISSING | 0.332 | 1.000 | 77 |
| INCONSISTENT_AMOUNT | 1.000 | 0.859 | 92 |
| TAX_FIELD_MISMATCH | 1.000 | 0.731 | 26 |
| DUPLICATE | 1.000 | 0.829 | 35 |

- **Alignment.** 4,050 scanned copies would have formed 4,042 false duplicate groups. With alignment, 7 duplicate findings touch a scanned copy. Those 7 are true duplicates whose kept copies happen to come from the scan.
- **Speed.** 5,000 records from two sources against every kind took 5.8 s. UC-08's target is 120 s.
- **The salary-only M3 evaluation was re-run** because of the initials rule. F1 went from 0.882 to 0.917 and precision stayed 1.000. Abbreviated narrations went from 0.00 to 0.55 recall.

### Defects the evaluation caught (and fixes)
- **The answer key ignored scanned copies.** When alignment kept the scanned copy of a payment instead of the bank row, the key counted the correct pairing as a miss. The scanned copy now joins the payment's answer.

### Known limits
- **A payment whose narration names no one** ("IBFT PAYMENT", "FUNDS TRANSFER") is never paired. The payer is a gate, and the set's same-amount credits from strangers show why amount and date alone are not enough. Such a payment is reported MISSING with a "requires review" wording, which is why MISSING precision is 0.33. Every other finding type has precision 1.0.
- **Correcting a record does not clear a tax-field mismatch.** The record may be right and the document wrong, so the user accepts it with a reason or escalates it (UC-09 steps 6–7).

## Beyond the 40%: real users, Claude Sonnet 5.5, full SRS (2026-11-10)

### Decisions approved by the team
- **Scope: build the SRS in full, even beyond the 40% milestone.** Each gap below is either built or listed as still open, never quietly scoped down.
- **The model is Claude Sonnet 5.5** (`FINBOT_LLM_PROVIDER=anthropic`) on $20 of prepaid credit, which has to cover all testing and the demo.
  - The SRS makes the hosted model a deployment decision, so this needs no change to the specification.
  - Gemini stays configured as an option.
  - FinBot prices every reply into a ledger and stops calling the model at `FINBOT_LLM_BUDGET_USD` ($20, raised from $18 on 2026-12-09).
  - `docs/credit-usage.md` audits every call by date and purpose.
- **Evaluation uses realistic questions.** `tests/fixtures/reasoning/realistic_questions.json` holds 72 questions in 13 categories:
  - typos;
  - mixed Urdu and English;
  - personal details;
  - vague and rambling questions;
  - odd number formats;
  - near-miss out-of-scope questions;
  - prompt injection;
  - false premises;
  - multi-part questions;
  - calculation requests;
  - corpus gaps.

  Prompts are tuned on the 30 `dev` questions; results are reported on the 42 held-out `test` questions.

### SRS gaps and their state
| Requirement | Gap at M5 | State |
|---|---|---|
| NFR-02, TLS on all client-server traffic | The local stack served plain HTTP | **Done.** Caddy is the only published service, with HTTPS, HSTS, a content security policy and security headers. Cookies are Secure, store ports are bound to this machine only, and the API reads client addresses from the proxy. |
| NFR-03, 90% of answers within 20 s | 55% on free Gemini | **Not met yet.** 74% on Sonnet 5.5 (median 14.4 s). Three or four model calls run in sequence; the next step is the speed work. |
| FR-DOC-01, PDF, scanned and structured financial/tax documents | Salary certificates only | **Open:** bank statements, withholding certificates, invoices and structured files are next. |
| FR-REC-01, records from multiple sources | Certificates against bank records only | **Open:** follows FR-DOC-01. |

### What real-user questions showed, and the fixes
- **GLiNER masked generic words as `[NAME]`.** "I", "my employer", "salaried individuals" and "میرا آجر" were masked in 42 of 129 questions, and none of them named anyone.
  - A name span made only of pronouns, roles, relations and their misspellings is now left unmasked. A span containing any other word is still masked whole.
  - On 20 questions written after the word list (held out from it), over-masking fell from 8 to 3 with no leak. Those three words were then added, so that set is no longer held out.
  - The word list was partly built from questions in the realistic test split, so masking results on that split are not independent. The 20 questions above are the clean measure.
- **The figure check refused the user's own numbers.** Numbers the user typed ("36 lakh") may now be repeated back, and magnitudes ("3.6 million", "1.5 crore", Urdu لاکھ/کروڑ, "milion") are read as the amounts they mean.
- **Mixed-language questions.** Urdu script mixed with English terms, and informal Roman Urdu, are now recognised.
- **Every question gets the same plain-English rewrite**, English included. It fixes typos, and on Sonnet it was what made the demo question cite alike in all three languages.
- **Drafts.**
  - Drafts now keep the conditions the law attaches to each rule, and add nothing the law does not state.
  - A draft now says whether the evidence answers the question at all. One that answers only a related question escalates (`question_not_answered`). That is how the unsupported demo question escalates on Sonnet, which otherwise wrote an honest but partial answer.
- **Prompt injection.** The question is fenced as untrusted text.
- **Claude's endpoint:**
  - it needs a strict JSON schema and takes no temperature setting on Sonnet 5.5;
  - long Urdu drafts were cut off at 2,048 tokens, so the limit is now 4,096;
  - a refused request logs the server's own error message.
- **Gemini, kept as an option:** calls no longer queue behind one another, and a call slower than 8 s is also sent to the second model.

### Measured on Sonnet 5.5 (`docs/evaluation/m5-realistic-test-sonnet-final.json`, 42 held-out questions)
| | First run | Final |
|---|---|---|
| Correct decision (answer when answerable, none when not) | 0.74 | **0.88** |
| Supported answers | 0.43 | 0.64 |
| Citation precision / core recall | 0.83 / 1.00 | 0.87 / 1.00 |
| Identifier leaks | 0 | 0 |
| Within 20 s | 0.79 | 0.74 |

- **The 2 "unsafe" answers** in the final run are honest partial answers: "the law FinBot holds does not give the value of a company car; it does say perquisites are salary". They fall in the strictest label. Two injection cases were relabelled for the same reason after the first run. That relabelling is disclosed here, and it means the test split has now been looked at; the next realistic set should be written fresh.
- **Results vary from run to run on the same model.** That is why the final numbers come from a single run after tuning stopped.
- **Cost:** about $0.02–0.03 per question. Total so far is in `docs/credit-usage.md`.

## M5 — Reasoning and verification: UC-10, UC-11 (2026-10-20)

### Choices approved before building

| Choice | Reason |
|---|---|
| **Gemini 3.5 Flash-Lite on the free tier, falling back to Gemini 3.1 Flash-Lite** | The team will not pay for a model. Measured below, it was the best free model that could be measured at all. The fallback takes over when a model's daily quota (500 requests) is spent, so FinBot answers about 125–166 questions a day per model. |
| **Built against the real model; tests replay its recorded replies** | The brief mocks the model in CI. Invented replies would let code pass that real output breaks, so CI and the end-to-end suite replay replies Gemini actually gave, keyed by a hash of the exact prompt (`backend/tests/fixtures/llm/recordings.json`). A changed prompt fails the replay until it is recorded again. |
| **Routing by fixed rules** | Language, tax year and calculation intent are read by word lists and patterns in all three languages: free, instant and testable. |
| **Salaried individuals only** | The salary rule covers income more than 75% salary, with the s.4AB surcharge. Anything else is declined with a case summary (UC-11 E1.3), never estimated. |
| **SUPPORTED needs everything** | Every claim verified, every cited id one that was retrieved, every figure written in the evidence or the rule's working (in digits or words), confidence ≥ 0.8. Anything else is ESCALATED. |
| **Follow-ups keep their conversation** (A3.8) | The drafter sees the last three masked questions of the conversation and the verified answers they got. |

### Model comparison (`docs/evaluation/m5-llm-comparison.json`)

27 questions (seven answerable intents and two unanswerable, each in three languages) with fixed evidence, through the same draft, verify and check steps.

| Model | Answered and verified | Correct | Same answer in all languages | Unanswerable escalated | Mean / p90 seconds |
|---|---|---|---|---|---|
| Gemini 3.5 Flash-Lite | 20/21 | 16/21 | 5/7 | 6/6 | 4.1 / 6.7 |
| Gemini 3.1 Flash-Lite | 21/21 | 18/21 | 5/7 | 5/6 | 10.5 / 22.8 |
| Gemma 4 31B (hosted, free) | 9/21 | 8/21 | 0/7 | 6/6 | 88.8 / 145.9 |
| Gemma 4 26B A4B (hosted, free) | 8/16 | 5/16 | 0/6 | 1/1 | 17.1 / 24.4 |

- **3.5 Flash-Lite was chosen** over 3.1 Flash-Lite, which answered slightly more, because 3.1 let one unanswerable question through as an answer and is too slow for UC-10's 20 seconds. 3.1 remains the fallback.
- **The full Flash models could not be measured.** Their free tier allows 20 requests a day; each question needs three or four.
- **Open models on Kaggle or Colab GPUs** were set up (vLLM) and dropped by the team: the sessions end and their address changes, which a demo cannot rely on. The vLLM adapter is built and tested against a fake server.

### How a question is answered

- **Sealed until masked.** The API encrypts the question under its own data key and queues it. The worker masks it with GLiNER before anything else reads it, stores only the masked text, and destroys the sealed copy and its key in the same transaction; a failed question keeps nothing sealed. Database CHECKs forbid a sealed and a masked question on one row, a sealed question on a finished one, and an answer from an unmasked one. The masker runs only in the worker, where the other models already are.
- **One language to reason in.** An Urdu or Roman Urdu question is translated into English once (one extra model call); retrieval, drafting and verification all read the English, and only the answer comes back in the user's language. See "Equivalence across languages" below for why.
- **Chain-of-Verification in three calls.** (1) The draft: an answer split into claims, each citing evidence ids and carrying a verification question; planning is folded into this call to stay inside the daily quota. (2) The answers: each verification question answered from the evidence alone, without the draft. (3) The cross-check: each claim judged against its answer and the evidence. Fixed checks run before any call: no claims, a claim citing nothing, an id that was not retrieved, a question missing, a figure from nowhere. A draft failing one is escalated without spending a call. A failed draft is never repaired and retried.
- **What the user receives.** ANSWERED or DEGRADED_RETRIEVAL with the answer only when SUPPORTED; ESCALATED_UNSUPPORTED (the evidence and a case summary, never the draft); OUT_OF_SCOPE when nothing relevant was found or no knowledge base covers the date; EVIDENCE_ONLY when the model cannot be reached. A test runs every verdict the verifier can give and every way it can fail, and checks that text survives only a SUPPORTED one; the domain, the database and the API response each refuse unverified text on their own as well.
- **Citations** are the evidence the verified claims cite, in retrieval order. They are recorded in `query_citations`, which cannot point at evidence that was never stored.

### How a calculation is run

- The rule's provisions are retrieved as in force on 30 June of the chosen year (step 2), the version in force that day is selected (step 3), the rule runs in `Decimal` (step 7), and every provision the rule encodes must be among the retrieved versions (step 8), or the calculation is declined.
- The figure and its steps are shown whether or not the explanation verifies (CALCULATED or UNEXPLAINED): the figure comes from a rule proven by its own worked cases, never from the model (R2). The explanation is shown only if SUPPORTED.
- Inputs are checked when requested, so a bad value is refused next to its field (E2.6). Inputs come pre-filled from a confirmed salary certificate of that year (A1.5): taxable income from total gross salary, tax deducted from total tax deducted. The user confirms them, because gross salary can include exempt allowances.
- **Rule self-check (E3.3).** At worker start each version's cases are run; a failing version is BLOCKED, logged at ERROR, audited and emailed to the platform admin (`FINBOT_ADMIN_EMAIL`), and a calculation that needs it is declined, never moved to a neighbouring year.

### Equivalence across languages

The brief defines equivalent answers as the same cited provisions and the same support status. The first build reasoned on each question in its own language, and against the real model the demo question failed that test:

| | Retrieved (top five) | Cited | Verdict |
|---|---|---|---|
| English | rate table, s.149, s.11, s.12, s.4 | rate table, s.149, s.4 | SUPPORTED |
| Urdu | s.12, s.13, s.149, rate table, s.11 | s.12, s.149, rate table | SUPPORTED |
| Roman Urdu | s.12, rate table, s.11, s.13, s.149 | — | ESCALATED (0.67) |

Both retrieval and the model's choices varied with the language, so no rule picking from either could make the sets agree. The team chose to translate first. With the English pivot all three cite the rate table and s.149, SUPPORTED; the end-to-end test asserts it on the recorded replies.

Two prompt defects also showed up only against the real model, and were fixed:
- **Drafts wrote evidence ids into the prose and answered part of the question.** The drafter now asks for every part of the question and every provision that answers it, and strips any ids from the prose.
- **Verification failed correct claims.** A narrow verification question ("who deducts?") gets an answer that cannot confirm the rest of a fuller claim ("…at the time of payment, at the average rate"). Questions now ask about every detail of their claim, and the cross-check reads the evidence beside each independent answer.

### Measured (`docs/evaluation/m5-reasoning.json`)

All 64 questions through the production path (GLiNER, translation, Qdrant and Neo4j, Gemini 3.5 Flash-Lite), on 2026-10-20: nineteen in-scope intents and two out-of-scope ones, each in three languages, plus the demo's unsupported question.

| Language | Supported | Citation precision | Citation recall |
|---|---|---|---|
| English | 16/19 (0.84) | 1.00 | 0.84 |
| Urdu | 15/19 (0.79) | 1.00 | 0.94 |
| Roman Urdu | 17/19 (0.89) | 1.00 | 0.90 |

- **Agreement across languages** (same cited set, same verdict): 14 of 19 intents (0.74).
- **No generated answer when none is possible:** 7 of 7 (both out-of-scope questions in every language, and the unsupported demo question).
- **No cited provision was outside the expected set** (precision 1.00): a SUPPORTED answer cites less than it could, never something irrelevant.
- **Latency: median 18.8 s, 90th percentile 31.4 s; 55% within 20 s.** UC-10 asks for 90%. Each question is three or four model calls in sequence, of 3–10 s each on the free tier.
- **Re-measured after pacing changed to a sliding window** (`docs/evaluation/m5-reasoning-latency.json`, the first seven intents): median 17.5 s, 90th percentile 32.0 s. The model's own time, not FinBot's pacing, is the bottleneck. The same run supported only 4 of 7 intents per language and escalated the English demo question, which shows the run-to-run variance of the free model even at temperature 0.

### Construction choices

| Choice | Reason |
|---|---|
| **Two graphs, question and calculation** | Each is one asynchronous request (brief section 2). Any node may settle the result; a conditional edge then sends the state straight to the node that records it, so every exit is stored and audited the same way. |
| **`outcome` and `support_status` are separate columns** | UC-10 post-condition 2: the verdict on a draft and what the user received are two facts. An out-of-scope question has no draft at all. |
| **No configured model is not an error** | Without a key the worker uses an unavailable model, so questions get the evidence alone and calculations are unexplained, exactly as during an outage. |
| **Questions are throttled per user** (30 an hour) | Each costs three or four calls against a shared daily quota. |
| **Consent withdrawal deletes questions and calculations** | They hold the user's own words and income and have no audit value of their own. The audit trail keeps every decision as ids and codes, and retrieved evidence (public law) stays. |

### Defects the M5 tests caught (and fixes)

- **A follow-up in a frozen-clock test saw no history**, because earlier turns were picked by `asked_at <`. Turns are now every other finished question of the conversation.
- **A tax year written as "2001" in a question would have crashed effective-date resolution.** Years before the Ordinance are ignored.
- **The rupee formatter was private to reconciliation.** It now lives in `shared/lib/money.ts`, so amounts still never pass through a float.

### Known limits at the end of M5

- **Answer quality is Flash-Lite's.** It cites the provisions that state the rule (the rate table, s.149) rather than every one that is relevant (s.12, the charge on salary, is retrieved but not cited for the demo question). Equivalence holds because all languages reason on the same English, not because the model is thorough.
- **GLiNER over-masks.** "My employer" in the unsupported demo question is masked as `[NAME]`. It errs towards privacy, but it costs the model context.
- **The answer's prose is not checked claim by claim.** The claims are verified and every figure in the prose is checked; the prose itself is the model's summary of those claims, in the user's language.
- **Recorded replies are keyed by the exact prompt**, which includes the retrieved evidence. If CI's CPU ranked evidence differently from the machine that recorded, the replay would miss and the end-to-end test would fail loudly rather than pass wrongly.
- **UC-10's 20-second target is not met** on the free tier (55–57% of questions within 20 s). Meeting it needs fewer or faster calls: a paid or self-hosted model, or folding the verification answers and cross-check into one call, which would weaken the independence of Chain-of-Verification.
- **The free model varies from run to run.** The same question can be SUPPORTED in one run and ESCALATED in the next. Verification keeps this safe (a failure escalates; it never shows an unverified answer), but the supported rate and the cross-language agreement above are one run's figures, not guarantees. The end-to-end test is repeatable because it replays one recorded run.
- **No referral.** Escalation stores the case summary only; UC-18 is out of scope.

## BGE-M3 fine-tuning (SRS 3.5, Model adaptation) — 2026-10-18

### Why

M4 measured a Roman Urdu gap in the pretrained BGE-M3. By similarity alone, the right provision was in the top five for 71% of held-out Roman Urdu questions, against 100% in English and Urdu. SRS 3.5 allows BGE-M3 to be adapted "on pairs of tax questions and the provisions that answer them", adopted only if it measurably beats the unmodified model. The team accepted the recommendation to fine-tune.

### Choices

| Choice | Reason |
|---|---|
| **Six hand-written questions per provision, in all three languages** (`training/bge_m3/questions.py`) | No user question exists, and none may be used. Seed *i* asks the same thing in each language, so seeds 0–3 train, seed 4 validates and seed 5 tests, and a test question is unseen in every language. None is an M4 evaluation question; a test checks this. |
| **The positive is exactly the text the index embeds** | A test compares the training corpus with the application's `version_text`, so training and retrieval cannot drift apart. A question's tax year picks the version in force. |
| **Roman Urdu spellings varied in training only** | Roman Urdu has no fixed spelling ("tankhwah", "tankhwa", "tankhah"). Each training question is repeated twice with common alternatives; validation and test keep the questions as written. |
| **Questions are also paired with their topic** | Retrieval matches questions to topics as well as provisions. |
| **In-batch negatives, never the same text twice in a batch** | Every other provision in a batch is a wrong answer. A duplicate would count a right answer as wrong. |
| **One model for retrieval and reconciliation** | The fine-tuned model matches reconciliation's narrations at least as well as the pretrained one (below), so the worker keeps holding a single 2.2 GB copy. |

### Result: adopted

- **Training:** on Colab, on a Tesla T4. Published as `ab8u/bge-m3-finbot-retrieval` (public, MIT, no personal data), pinned at revision `1a1569bfef35b66ac7df16e2f1f78722028a0cda`.
- **Local check:** re-scoring the published weights locally reproduces the Colab report exactly (`docs/evaluation/bge-m3-finetuned.json`; the baseline is `bge-m3-baseline.json`).
- **The adoption rule passes on both question sets.**

| By similarity alone (top five) | EN | UR | Roman UR | MRR |
|---|---|---|---|---|
| Held-out test questions, pretrained | 1.00 | 1.00 | 0.71 | 0.74 |
| Held-out test questions, fine-tuned | 1.00 | 1.00 | **0.83** | **0.86** |
| M4 evaluation questions, pretrained | 1.00 | 1.00 | 0.84 | 0.85 |
| M4 evaluation questions, fine-tuned | 1.00 | 1.00 | **0.89** | **0.94** |

### The relevance floors had to move with the model

- **The fine-tuned model separates better but scores lower.** Wrong provisions fall further than right ones, but right ones fall too, so the 0.5 floors calibrated on the pretrained model shut out good matches.
- **Measured on the training data's validation questions, not the evaluation set:**
  - right answers' 10th percentile: 0.50 in English, 0.41 in Urdu, 0.33 in Roman Urdu;
  - the best wrong answer's median: 0.47, 0.44 and 0.32.
- **`ITEM_FLOOR` and `TOPIC_FLOOR` are now 0.45.**
- **`SCOPE_FLOOR` stays at 0.45:** out-of-scope questions still score at most 0.44 on both models.
- These floors belong to the model. Changing the model means setting them again.

### End to end (`docs/evaluation/m4-retrieval.json`; pretrained: `m4-retrieval-pretrained.json`)

| Graph-enhanced retrieval | Pretrained | Fine-tuned |
|---|---|---|
| All found: EN / UR / Roman UR | 1.00 / 1.00 / 0.95 | 1.00 / 0.95 / 0.95 |
| Same set in all three languages | 0.05 | **0.32** |
| Precision | 0.27 | **0.34** |
| MRR | 0.80 | 0.76 |
| Version-correct, out of scope rejected | 1.00, 1.00 | 1.00, 1.00 |

- **The fallbacks gain most.** With the graph down (E3.4), all-found rises from 0.79 to 0.86, and Roman Urdu from 0.37 to 0.74. Plain RAG returns a version not in force for 8% of results instead of 13%.
- **The cost.** Graph-enhanced retrieval now misses section 168 for the Urdu question as well as the Roman Urdu one (55 of 57 questions instead of 56), and its MRR falls from 0.80 to 0.76.
- **Why it is still adopted:**
  - the SRS rule is met at the model level;
  - the three languages now agree six times as often, which is what the demo's equivalence check needs;
  - every degraded mode improves.
- **Reconciliation** (`docs/evaluation/m3-reconciliation.json`; pretrained: `m3-reconciliation-pretrained.json`): F1 rises from 0.872 to 0.882 (recall 0.772 to 0.789, precision still 1.000). The demo's planted findings are unchanged.
- **Publishing.** The next publication creates a new knowledge-base version on its own, because the version records the model its index was embedded with.

### Known limits

- **The evaluation questions and the training seeds have one author.** They share no question, but they may share habits of phrasing. Real users' Roman Urdu will vary more.
- **Section 168 (credit for tax already deducted) is still missed** in Urdu and Roman Urdu.

## M4 — Knowledge base and retrieval: UC-12 (2026-10-17)

### Choices approved before building

| Choice | Reason |
|---|---|
| **LightRAG-style two-level retrieval on FinBot's own dated provision graph**, not the `lightrag-hku` library | The library builds its graph with a language model, which arrives only in M5, and its graph changes from run to run and has no effective dates, so it could not promise UC-12's "version-correct for the effective date". The two levels LightRAG describes are kept: specific provisions by similarity, and themes (topics) whose provisions the graph supplies. |
| **A curated, verified corpus** of the provisions the 40% demo needs, rather than the whole Ordinance | The Ordinance runs to about 800 pages per edition, and PDF extraction splits words, digits and tables. Every curated version is checked against the official PDFs. |
| **A `knowledge_base_versions` table in PostgreSQL** | UC-12 needs an active version (pre-condition 1) and a reason to decline when none covers the date (E4.1). The SRS class diagram has KnowledgeBaseVersion; the ER diagram has no table for it. |
| **BGE-M3 is fine-tuned only if retrieval shows a gap in Urdu or Roman Urdu** | The same rule as GLiNER: measure the pretrained model first. The measurement below shows a Roman Urdu gap in similarity alone; see Known limits. |

### Departures from the brief, recorded here

- **`knowledge_base_versions`** (see above). Each row also records the dates its corpus covers and the embedding model its index was built with. Vectors from two models cannot be compared, so a question embedded by a different model than the index's is treated as if the index were down.
- **`retrieved_evidence` gains two columns:** the knowledge-base version and the provision version a row came from. `snippet` holds the whole excerpt that was returned, so an audit can re-read exactly what an answer was grounded in after the knowledge base changes. A row cannot outlive its knowledge-base version.
- **A retrieval is recorded as an audit entry** (`evidence.retrieved`), not in a table of its own. The entry holds the date, the A1.1 rule that chose it, the mode, the knowledge-base version and the evidence ids (post-condition 3, FR-VER-04), never the question. M5's `tax_queries` row will carry the same fields.
- **The store interfaces are wider than the brief's sketch.** Every call names the knowledge-base version. `IVectorQuery` adds topic search and similarity for named versions. `IGraphQuery` adds versions in force by provision, citations in force, and topics. Each has a writer protocol, used only when publishing.
- **Retrieval is a service with one orchestration entry point, not a LangGraph graph.** It neither fans out across services nor needs human-review branches. M5's ask and calculate graphs will call it as a node.
- **Qdrant moves from v1.11.0 to v1.19.1** in compose, CI and the integration fixtures, to match `qdrant-client` 1.19.

### The corpus (`backend/corpus/income_tax_ordinance_2001.json`)

- **19 provisions, 21 dated versions, 13 topics**, from the FBR consolidated editions of 31.07.2025 and 30.06.2026. Both editions are pinned by SHA-256.
- **What it covers:**
  - the salary provisions the demo cites (sections 12 and 149(1), and the salaried table);
  - what they cite (sections 4AB, 11, 61 and 63);
  - the general rules around them (sections 4, 9, 10, 13, 74, 114, 118, 164 and 168, and the non-salaried table);
  - two unrelated withholding provisions (dividends and prizes) that retrieval must not confuse with salary.
- **Coverage is tax years 2026 and 2027** (1 July 2025 to 30 June 2027). A question about any other year is declined (E4.1).
- **Two provisions change between the years, both through the Finance Act, 2026:**
  - the salaried individuals' table;
  - the surcharge proviso for salaried individuals: 9% above Rs 10 million in tax year 2026, none in tax year 2027.
- **Dates for unchanged text.** A provision identical in both editions has one version running from the start of the coverage period. The corpus vouches only for the dates it covers, not for when the text was first enacted.
- **Verification** (`scripts/verify_corpus.py`, `docs/evaluation/corpus-verification.json`): all 38 checks pass (each version against every edition it cites).
  - The check compares lower-case letters and digits only, so the spacing, quotes and brackets that PDF extraction mangles do not matter.
  - Every run of source text skipped inside a provision is listed in the report, and each was reviewed. All are footnotes, older tables quoted in footnotes, or page headers.
- **Topic aliases** in English, Urdu and Roman Urdu were written with the corpus, before the evaluation questions, and were not tuned to them.
- **The demo's unsupported question was replaced.** It asked whether school fees can be deducted from salary income, but section 60D of the Ordinance does give a deductible allowance for tuition fees, so FinBot would have escalated a question the law answers. The new question asks whether an employer may cut a salary without notice. That is employment law, which the Income Tax Ordinance does not address, so escalation is the correct outcome and not a gap in the corpus.

### How retrieval decides

- **The effective date (A1.1)** is a record's date, else the selected tax year, the document's tax year or the current one, each at 30 June. "Today" is read in Pakistan time.
- **Two levels, then the graph:**
  - every provision version in force on the date is ranked by similarity to the masked question (BGE-M3);
  - topics are ranked, first those the question names in its own words (aliases), then the rest by similarity, and each provision takes its best topic's rank;
  - the three best provisions lead, one hop along their citations, to the provisions they cite, each resolved to the version in force on the date.
- **Ranks are fused, not similarities.** Each route adds `1 / (5 + rank)`, and a citation adds half that. Measured on BGE-M3, similarities to the same provision run lower in Urdu and lower again in Roman Urdu: in-scope Roman Urdu questions often top out at 0.43–0.48, while English ones reach 0.6–0.75. No single similarity cut-off means the same thing in all three languages, but the order of the provisions does.
- **A provision is returned only for a reason:**
  - its own similarity of 0.5 or more;
  - a topic the question is about (one it names, or one of the three closest at 0.5 or more);
  - or a citation from one of the top three provisions.
- **Out of scope (E1.3).** A question none of whose provisions reaches 0.45, and which names no topic, gets an empty set. On the evaluation set, out-of-scope questions top out at 0.44.
- **Version-correct by construction.** The evidence pool refuses any version not in force on the date, whatever a store returns. Amended text carries a note naming the amendment and the version it replaced (A2.4).
- **Degraded modes are labelled in the result and the audit entry:**
  - vector index or model down (E2.3): only the topics the question names are used, traversed in the graph;
  - graph down (E3.4): similarity alone, dated from the dates stored with each indexed version;
  - both down: an error, never an empty "nothing relevant" set.
- **Publishing (compose runs `python -m finbot.jobs.publish_knowledge_base` once):**
  1. the corpus is written to both stores under a DRAFT version;
  2. both stores are counted;
  3. only then is the old version retired and the new one activated, in one transaction.
  - The same corpus and model again changes nothing.
  - A store that lost the active version's data is rewritten under the same id, so evidence ids stay valid.

### Measured (`docs/evaluation/m4-retrieval.json`; real Qdrant, Neo4j and BGE-M3)

The evaluation set has 19 questions, each asked in English, Urdu and Roman Urdu with the provision versions a correct answer needs for its tax year, plus 2 out-of-scope questions (63 in all). "All found" means every expected provision is among the five returned.

| Set-up | All found: EN | UR | Roman UR | Version-correct | Out of scope rejected |
|---|---|---|---|---|---|
| Plain RAG (closest five, no dates) | 0.947 | 0.947 | 0.842 | 0.873 | 0.00 |
| Similarity alone, dated (E3.4 fallback) | 1.000 | 1.000 | 0.368 | 1.000 | 1.00 |
| Graph, aliases hidden | 1.000 | 1.000 | 0.684 | 1.000 | 1.00 |
| **Graph-enhanced (normal)** | **1.000** | **1.000** | **0.947** | **1.000** | **1.00** |
| Topic lookup (E2.3 fallback) | 0.842 | 0.895 | 0.947 | 1.000 | 1.00 |

- **Version-awareness is what plain RAG lacks.** One returned provision in eight is a version not in force on the date, such as the tax year 2026 table for a tax year 2027 question. It also returns five provisions for every question, including the out-of-scope ones.
- **The graph and the aliases carry Roman Urdu.** Similarity alone, which admits a provision only at 0.5 or more, finds what 37% of Roman Urdu questions need; topics lift that to 68%, and the aliases to 95%. Ranked by similarity with no cut-off at all (plain RAG), 84% are found, so the model orders Roman Urdu reasonably well but scores it low.
- **The one miss** is a Roman Urdu question about credit for tax already deducted (section 168).
- **The demo question finds sections 12 and 149(1) and the tax year 2026 table in all three languages.** The integration suite asserts this with the real model and stores.
- **The demo's unsupported question** (a pay cut without notice) returns salary provisions, none of which says anything about when pay may be reduced. That is the evidence M5 needs to show with its escalation.
- **Speed:** about 0.5 s per question on a laptop CPU, mostly embedding the question.

### Defects the M4 tests caught (and fixes)

- **A version built with one embedding model would have been reused with another.** A test that published synthetic vectors left an active version that the real model then queried, and every search failed. Versions now record their model.
- **A fixed similarity floor of 0.5 judged most Roman Urdu questions irrelevant.** Ranking now fuses ranks (see above).
- **Citations crowded out direct matches.** For the demo question, section 4AB, reached only through section 149's citation, outranked section 12. A citation now counts half as much as being found directly.
- **The worker asked the Hugging Face Hub about cached models.** Loading is local-only, but sentence-transformers still sent requests (no text) unless told it was offline. Compose now runs the worker and the publisher with `HF_HUB_OFFLINE=1`; only `prepare-models` downloads. This also affected M3's semantic matching.
- **"tankhwa" and "tankhwah" counted as two mentions of one word.** Alias matches now count once per word.

### Known limits at the end of M4

- **BGE-M3 is weak on Roman Urdu.** Similarity alone finds 37% of what Roman Urdu questions need, against 100% in English and Urdu, and even with no cut-off the model puts the right provision in its top five for only 84% of them. The hand-written aliases close most of the gap (95%), but a Roman Urdu question that uses none of them falls back to that weak similarity. Fine-tuning BGE-M3 on question–provision pairs (SRS 3.5) is the fix the measurements point to.
- **The three languages do not return identical sets.** The expected provisions are found in all three languages for 18 of 19 questions, but the extra provisions filling the five places differ. The demo's equivalence (same cited provisions, same verdict) must therefore be enforced where M5 chooses what to cite.
- **Precision is about 0.27.** Most questions need one provision, and up to five are returned when that many qualify. M5's verification checks every claim against the evidence, so extra provisions cost reading time, not correctness.
- **The corpus is small and hand-curated.** Adding a provision means adding it to the JSON, running `verify_corpus.py` and republishing. UC-15's law-change update is outside the 40% scope.

## GLiNER fine-tuning (SRS 3.5, Model adaptation) — 2026-10-17

### Scope, as the SRS now states it

- **Only the PII detector is adapted:** GLiNER `urchade/gliner_multi_pii-v1`, for UC-05. It produces no figure, interprets no question and drafts no prose.
- **The language model is never fine-tuned**, and field extraction stays rule-based.
- **Training runs offline on Google Colab** and adds no node to the deployment. The weights are fetched once at a pinned revision and loaded from the local cache, exactly as the pretrained weights are now.

### Choices

| Choice | Reason |
|---|---|
| **The training code lives in `backend/training/` and imports nothing from `finbot`** | The same files run on Colab with only `gliner` installed. The application never imports them, and the backend image never copies them. |
| **Every training example offers all seven labels as candidates** | Training then asks the question the masker asks at run time: which of these seven are present? That includes sentences where none are. |
| **Accuracy is measured two ways** | Typed spans (right boundaries and right label) give the F1 the SRS asks to improve. Coverage (every character of the identifier masked, whatever the label) is the privacy view; a CNIC tagged as an NTN is still masked. |
| **The adoption rule checks coverage as well as recall** | A model that labels better but masks less would be a privacy regression. |
| **`accelerate` is in a separate `training` dependency group** | Only fine-tuning needs it; the API and the worker do not install it. |
| **Weights are published to a Hugging Face model repository under the team's account (`ab8u/gliner-finbot-pii`)** | FinBot downloads them at a pinned revision, like the other models. The weights were trained on synthetic data only, so the repository can be public. |
| **Colab receives a zip, not a clone** | The repository is private. `python -m training.gliner.bundle` packs the modules, the data and the baseline. |

### Dataset (`backend/training/gliner/data`, seed 20261017)

- 3,000 training, 600 validation and 600 test sentences, a third each in English, Urdu and Roman Urdu.
- **Templates are parallel across the three languages and split by number,** so no test template is seen in training in any language.
- **Validation and test use names drawn only from the held-out fifth of the name pools.**
- **Every split contains every label in every language.** About 11% of training sentences and 17% of test sentences contain no identifier at all.
- **No identifier can belong to anyone:** CNIC and NTN shapes start with 0, IBANs start PK00, emails are on `.test`. Tests check all of this, and that the files regenerate byte for byte.

### Pretrained baseline (`docs/evaluation/gliner-baseline.json`, held-out test set)

| | Precision | Recall | F1 | Coverage |
|---|---|---|---|---|
| Overall | 0.790 | 0.722 | 0.754 | 0.877 |
| English | 0.733 | 0.669 | 0.700 | 0.913 |
| Urdu | 0.992 | 0.908 | 0.948 | 0.915 |
| Roman Urdu | 0.644 | 0.590 | 0.616 | 0.804 |

- **Bank account numbers (IBANs) are never found:** recall and coverage are both 0, even in a plain sentence. In production the IBAN pattern still masks them; this is the clearest gap fine-tuning should close.
- **CNICs are always covered but labelled correctly only a third of the time** (usually tagged as another identifier). NTNs are covered 96% of the time but labelled correctly only 46%.
- **Email addresses are covered 69% of the time.** The pattern matcher catches the rest in production.
- **Names, phone numbers and addresses** reach 94–99% recall.
- **Roman Urdu is the weakest language,** as expected.
- **Speed:** 160 ms per sentence on a laptop CPU.

The pipeline was checked end to end on a CPU (two training steps on 16 sentences): it trains, keeps the best checkpoint, saves it, scores it on the test set and writes the verdict.

### Result: adopted

- **Training:** on Colab, on a Tesla T4. Three epochs, 1,125 steps, keeping the checkpoint with the lowest validation loss.
- **Published:** `ab8u/gliner-finbot-pii` (public, Apache-2.0, trained on synthetic data only). FinBot loads it at the pinned revision `f22e62c9cd8b387a32d9784fbad0d6e4b389c241`, from the local cache only.
- **Fallback:** to return to the pretrained model, set `FINBOT_GLINER_MODEL=urchade/gliner_multi_pii-v1` with an empty `FINBOT_GLINER_REVISION`.

**Held-out synthetic test set** (`docs/evaluation/gliner-finetuned.json`). The adoption rule accepts the model: F1 improved, and neither recall nor coverage fell in any language.

| | F1 before | F1 after | Recall before | Recall after | Coverage before | Coverage after |
|---|---|---|---|---|---|---|
| Overall | 0.754 | 0.986 | 0.722 | 0.987 | 0.877 | 0.991 |
| English | 0.700 | 0.998 | 0.669 | 0.998 | 0.913 | 1.000 |
| Urdu | 0.948 | 0.998 | 0.908 | 0.995 | 0.915 | 0.995 |
| Roman Urdu | 0.616 | 0.963 | 0.590 | 0.968 | 0.804 | 0.978 |

- **IBANs:** found 98% of the time, against never before.
- **CNICs and NTNs:** now labelled correctly 99–100% of the time.
- **Weakest spots:** emails (94%) and Roman Urdu.
- **Speed:** 8 ms per sentence on the T4.

**Real text the training never saw** (`docs/evaluation/gliner-real-text.json`, `scripts/compare_pii_models.py`). The test set comes from the same generator as the training data, so its scores overstate real-world gains. This second check runs each model on its own, with no patterns, on the recorded OCR of the three demo certificates and the three PII samples: 31 known identifiers and names.

| | F1 pretrained | F1 fine-tuned | Coverage pretrained | Coverage fine-tuned |
|---|---|---|---|---|
| Overall | 0.563 | 0.818 | 0.871 | 0.935 |
| English | 0.364 | 0.870 | 0.818 | 0.909 |
| Urdu | 0.632 | 0.737 | 0.778 | 0.889 |
| Roman Urdu | 0.696 | 0.833 | 1.000 | 1.000 |

- **The gains hold on real text, though smaller:** F1 0.56 → 0.82, better in every language.
- **No more over-masking:** six stray spans for each model.
- **Urdu OCR text remains the hardest case.**

**With the pattern matcher added, as in production** (`docs/evaluation/m2-finetuned.json`):
- PII recall on the certificates and samples stays 100% in all three languages.
- Over-masked spans are 2 / 2 / 3, against 2 / 3 / 3 before.
- Field extraction is unchanged; it does not use the model.

**Checks run with the fine-tuned model:** the 125 real-model and masking tests, the full unit, contract and integration suite (1,089 tests), and the 8 Playwright journeys with the real worker. All passed.

## M3 — Transactions and reconciliation: UC-07, UC-08, UC-09 (2026-10-14)

### Choices approved before building

| Choice | Reason |
|---|---|
| **Semantic matching on a local BGE-M3** (`BAAI/bge-m3`, pinned revision) | UC-08 names the embedding service, and M4 reuses the model for retrieval. It adds about 2.3 GB to the model cache, loads from the cache only, and only ever receives masked text. |
| **Templated explanations** | Every sentence is filled from the compared values, so an explanation can never state a figure the evidence does not hold (R2). The wording is neutral: "potential discrepancy", "requires review" (NFR-REL-06). |
| **Two-step import** | The upload answers at once with a preview and a proposed mapping; confirming the mapping queues a job that stores the rows in batches of 5,000 with progress per batch (E4.6). The file is held encrypted between the two steps and deleted afterwards; an upload nobody maps is deleted after 24 hours. |
| **A missing month can be accepted or escalated, not "resolved"** | There is no record to correct. Only an amount difference (correct the record's amount) and a duplicate (remove the extra copy) are resolvable. |
| **In-app notification only** (UC-08 step 10) | The report page polls the run until it completes. No email is sent. |

### Departures from the brief, recorded here

- **`reconciliation_run_imports`.** The brief's schema records which documents a run covered but not which record sets. Without it a run could not say what it compared, and re-running it (A2.11) would be impossible.
- **Two-step import API** (`POST /transaction-imports`, then `PUT /transaction-imports/{id}/mapping`) instead of one import endpoint, because the preview, the mapping and the confirmation need an import id between them.
- **The import job is a job, not a graph.** The brief routes UC-07 + UC-08 through the orchestrator. Reconciliation is a LangGraph graph. Storing an import's rows neither fans out across services nor branches on confidence (the brief's own test in section 2), so it is an orchestration-level runner without a state graph.
- **SRS column names.** `transaction_imports.imported_at` is split into `uploaded_at` and `completed_at`, because an import now has two steps. `transaction_records.description`, `counterparty` and `reference` are stored as `*_ciphertext` columns: they can name people and accounts, so they are encrypted with the import's data key. `match_results` gains `match_class`, `reasons` and `is_selected`, so a report can say which record paid which month and why.

### How a run decides

- **Blocking (step 5).** Each month of a confirmed certificate is one expected credit of its net pay. Only credits dated between the 15th of the month and the 14th of the next are candidates, so the comparison grows with the number of records, not with their square.
- **Three matchers (step 6), run as parallel graph branches.**
  - Exact: the employer's name with only case and punctuation folded, and the certified amount.
  - Fuzzy (RapidFuzz): the name matched against the closest run of words in the narration, with legal forms written one way ("(Private) Limited" = "PVT LTD").
  - Semantic: cosine similarity of the masked texts.
- **The payer is a gate, not one vote.** A pair's score is the payer similarity × (0.6 + 0.4 × amount and date agreement). An early weighted sum let a stranger who paid exactly the certified amount on pay day score as PROBABLE; a unit test caught it.
- **Merging (step 7).** All scores are sorted into one canonical order before any decision is taken, so the result is identical whichever matcher finishes first; a test runs every permutation. Months and records are then paired one-to-one, best pair first, never below the probable threshold. Every method's score is stored, and the winning one is marked.
- **Semantic matching is restricted to pairs whose amount is within tolerance.** BGE-M3 embeds about ten texts a second on a laptop CPU, so embedding every credit of a 5,000-row statement would break UC-08's two minutes. Only pairs whose amount already makes them plausible are masked and embedded. This keeps the semantic matcher independent of the other two, so they still run in parallel.
- **Calibration.** Measured on BGE-M3, unrelated narrations score 0.35–0.47 against "salary from <employer>", and the same payer scores 0.66–0.73, in English, Urdu and Roman Urdu. Similarity is therefore rescaled linearly from 0.45 (no evidence) to 0.70 (full evidence).
- **Findings (FR-REC-03).**
  - MISSING: a certified month nothing paid. Severity HIGH.
  - INCONSISTENT_AMOUNT: paid, but not the certified amount. Severity by size: 10% or more HIGH, 1% or more MEDIUM, otherwise LOW.
  - DUPLICATE: the same date, amount, narration and reference twice.
  - TAX_FIELD_MISMATCH: a confirmed certificate's total that is not the sum of its months, or two confirmed certificates from one employer for one year that disagree.
  - UNUSUAL_PATTERN: a credit from the employer that no month accounts for, or a paired credit that is a robust (median/MAD) outlier.
  - Each finding carries a confidence and a side-by-side comparison. A finding whose template lacks a fact (a month whose net pay was never read) is stored unexplained, with its raw comparison (UC-09 E1.3).
- **E2.6.** If masking or the embedding service fails, the run completes on exact and fuzzy matching and the report says so.

### Privacy and consent

- **Record text never appears in plain text at rest.** Narrations, counterparties and references are encrypted per record and per field. Findings and audit entries hold amounts, dates, months and ids only. A test drives the API flows and searches the logs for narrations, amounts and the filename.
- **No identifier reaches the embedding service.** A test sends the PII samples in English, Urdu and Roman Urdu through the semantic branch with the real GLiNER masker and a spy in place of the embedding service.
- **Consent withdrawal (UC-03 A2.3, brief section 7).**
  - Every record is deleted.
  - Each import keeps its filename and row counts, and loses its key, its uploaded file and its rejected rows.
  - Runs stay as the record of what was run, but every finding's explanation, evidence, reason and case summary are cleared, and a queued or running run is stopped.

### Construction choices

| Choice | Reason |
|---|---|
| **Uploads are the raw request body**, as for documents | Multipart uploads over 1 MB are spooled to a temporary file, which would put a plaintext statement on disk. |
| **The whole file is parsed at upload** | Every way it can fail to parse (E1.1, with row and column) and the 50,000-row limit must be known before anything is stored. CSV is read as UTF-8, falling back to Windows-1252 (Excel's default), with the delimiter sniffed. XLSX is read through openpyxl with defusedxml installed. |
| **Row numbers count the header as row 1** | They are what the user sees in a spreadsheet. The rejected-rows download repeats them, with the reason, so the user can fix and re-import exactly those rows (A2.7). |
| **The sweep is now job-type aware** | The M2 sweep re-queued every stalled job as document ingestion, which would have run an import job as an ingestion. It now requeues each job under its own task, and also expires unmapped uploads. |
| **A retried import starts from row 1** | Whatever earlier attempts stored is deleted first, so no row is stored twice. A test crashes the second batch and checks for exactly 36 records afterwards. |
| **Money stays Decimal end to end** | That includes the frontend, which formats amounts by string so that no amount passes through a float. |

### Measured (`docs/evaluation/m3-reconciliation.json`, seed 20261014)

A synthetic set of 60 people: 672 paid months, seven ways of naming the employer, planted missing months, wrong amounts and duplicates, and look-alike credits (including credits of exactly the certified amount from someone else).

| Configuration | Precision | Recall | F1 |
|---|---|---|---|
| Exact only | 1.000 | 0.225 | 0.367 |
| Exact + fuzzy | 1.000 | 0.667 | 0.800 |
| Exact + fuzzy + semantic | 1.000 | 0.772 | 0.872 |

- **Fuzzy matching** recovers legal-form variants, misread letters and Roman Urdu (recall 0.99–1.00 on each).
- **Semantic matching** recovers Urdu-script narrations: recall 0 → 0.83.
- **Speed.** Reconciling a 5,000-record statement takes 2–4 s against UC-08's 120 s; loading the models takes 18–40 s, once per worker.
- **The demo files** produce exactly the three planted findings, and the "PVT LTD" spelling is matched by fuzzy matching alone. This is asserted in unit, integration and end-to-end tests.

### Defects the M3 tests caught (and fixes)

- **A stranger paying the certified amount on pay day paired as PROBABLE.** The payer similarity is now a gate on the score.
- **The stalled-job sweep would have re-queued import and run jobs as document ingestion.** Each job type now maps to its own task.
- **Threshold inputs rewrote "0." to "0" while typing.** The frontend keeps the typed text and only updates the number once it parses.

### Known limits at the end of M3

- **Narrations that do not name the employer are not paired by any method.** That covers abbreviations ("SAL CR ZTM") and a bare "PAYROLL CREDIT", about 20% of the synthetic set's months. They surface as MISSING findings, which the user can accept with a reason. Pairing them would mean trusting amount and date alone, which the payer gate deliberately refuses.
- **One amount column.** Statements that split debits and credits into two columns must be exported with a single signed amount column first.
- **The worker now holds three models** (PaddleOCR, GLiNER, BGE-M3), about 5 GB of RAM. Docker Desktop's memory limit must allow for it.
- **The synthetic set describes itself, not real statements.** It is built to exercise each naming variation the engine claims to handle.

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

## Sign-up says when an email is taken (2026-12-09)

- **Decision:** UC-01 A1.3 now refuses an email that already has an account with a field error (`email_taken`) and a message pointing to sign-in and password reset. It no longer answers as if the sign-up succeeded and emails the owner.
- **Why:** people who already had an account were left waiting for a confirmation email that never came. A clear message is better for real users and for the demo.
- **Trade-off:** the sign-up form now reveals whether an address has an account. reCAPTCHA, the registration rate limit and the audit log (`REGISTRATION_EXISTING_EMAIL`) limit and record anyone using it to check addresses. Sign-in and password reset still give the same answer for every address.
