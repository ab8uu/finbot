# Changelog

Every change users or operators would notice, newest first. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions follow
[Semantic Versioning](https://semver.org/). A version tag (`v0.4.0`) publishes
the images and a GitHub release with that version's notes
(`.github/workflows/release.yml`); update this file in the same pull request as
the change.

## [Unreleased]

### Added
- Reports download as professional PDFs: a small download icon at the side of
  the reconciliation, tax calculation and confirmed-document cards saves an A4
  report with a FinBot header, summary, tables, page numbers and the
  disclaimer (`shared/lib/reportPdf.ts`, using jsPDF, loaded only on click).
- `demo/clean/`: demo documents with no smudge or blur. FinBot's own OCR and
  extraction read every value in them confidently, so they need no review.
- FinBot asks follow-up questions when a question leaves out facts the answer
  depends on (tax year, kind of income, filer status, an amount), or when the
  law it holds answers only part. The questions appear under the answer, and
  the next turn sees them. New column `tax_queries.follow_up_questions`
  (migration 0014).
- When a document has values FinBot could not read clearly, its card asks
  "I read X as Y. Is that right?" with Yes / No, fix it.
- Settings, Privacy & data: "Your files" lists every uploaded document and
  bank-records file, and a document can be deleted there.

### Changed
- The + menu has one option, "Upload a document". FinBot detects whether the
  file is a salary certificate, withholding certificate, invoice, bank
  statement or a bank-records export (`document_type` is now optional on
  `POST /documents`; migration 0013 adds `financial_documents.detect_type`).
  Earlier uploads are no longer listed in the menu.
- Document review, bank-records column matching, the reconciliation report and
  discrepancy decisions now open inside their chat cards. The separate
  Documents, Bank records, Reconciliation, Ask and Calculate pages are removed;
  their old addresses go to the chat home. "Calculate the figure" now asks in
  the chat.
- Source code carries no comments or docstrings; `docs/project-structure.md`
  maps each feature to its folders and files, and `docs/code-map.md` gives
  line numbers. The docstring lint rule is off.
- While FinBot works on a question it shows one quiet "Thinking…" line, as
  Claude does, instead of four timed steps; the steps can still be opened under
  a finished answer.
- The demo pack has every kind of file FinBot reads: a scanned bank statement
  PDF, a photographed withholding certificate and an invoice image join the
  certificates, CSV and Excel records. `demo/README.md` lists demo questions in
  English, Roman Urdu and Urdu, with and without documents.
- Greetings, thanks, "what can you do?" and goodbyes get an instant fixed reply in
  English, Roman Urdu or Urdu, with no model call and no worker run.
- A tax question whose answer is only partly confirmed now shows the confirmed
  points instead of failing outright; nothing unconfirmed is shown, and
  calculations stay all-or-nothing.
- Answers are written for ordinary Pakistanis: a direct one-line answer, short
  points, legal terms explained in plain words.
- A question sent with a document shows its text at once, not "Your question".
- The model budget stop is $20 (was $18).
- The chat box has no mode or tax-year picker. FinBot reads from the message
  whether it is a question, a calculation ("calculate tax on 36 lakh salary") or
  a reconciliation ("compare my certificate with my bank statement"), and the
  tax year it names ("2026", "TY2026", "2025-26"); a chat remembers the last
  year named.
- Signing up with an email that already has an account now says so on the
  email field ("An account already exists with this email. Sign in, or reset
  your password if you forgot it.") instead of looking like a new sign-up. No
  email is sent; the attempt is still audited. This changes UC-01 A1.3; see
  `docs/decisions.md`.
- The password strength meter moves while you type an everyday password: its
  bars step at about 10 thousand, 10 million and 10 billion guesses instead of
  sitting on one red bar until the password is already long. "Strong" still
  means the server's bar of 10 billion guesses.
- Production runs several API processes (`FINBOT_API_PROCESSES`, default 4) and
  sizes each one's database pool (`FINBOT_DB_POOL_SIZE`,
  `FINBOT_DB_POOL_MAX_OVERFLOW`, default 8 + 8) so the total stays under
  PostgreSQL's 100 connections. A load test up to 2,000 concurrent users showed
  one process tops out near 80 requests/s, and that unsized pools across
  several processes made PostgreSQL refuse connections. Results and guidance
  are in docs/operations.md, "Capacity".
- The load test also covers the chat list and opening a chat, and runs with no
  Claude key, so it cannot spend credit.
- Smoother scrolling: about 13 → 51 frames a second on the landing page on a
  slowed-down CPU, with the look unchanged. The page gradient now sits on a
  fixed layer the browser composites once (it used to repaint on every scroll
  step), cards and headers no longer use backdrop blur, the backdrop's sheen
  no longer blends with the page, and the composer's glowing border animates
  only while you type.
- A new look across the whole site (landing page, sign-in, chat and admin), after
  the 2026 design references: white panels with hairline borders, one blue
  accent, monospace labels and a serif beside the sans, over the existing
  sky-to-cream background. Dark mode is deep navy instead of emerald. The
  sidebar is a quiet panel without drifting glows.
- Landing page: numbered sections (01-05), a "New" pill, a row of plain facts
  under the hero (free, 5 tax years, 3 languages, 4 document types) and
  large-numbered "How it works" steps.
- The logo and the admin chart's sign-ups colour follow the theme, so they stay
  visible in dark mode; the admin menu's selected item no longer turns white in
  dark mode.
- Document, reconciliation and tax screens use the theme's colours instead of
  plain greys, reds and ambers, so they match the rest of the site.

### Added
- Account settings in three tabs: **Profile** (who you are, name and email),
  **Security** (password, signed-in devices) and **Privacy & data** (document
  consent, download, delete). The open tab is kept in the address
  (`/profile?tab=security`), and "give consent" links open the right tab.
- Signed-in devices: see how many browsers are signed in and sign out of all
  the others without changing the password
  (`GET /api/v1/profile/sessions`, `POST /api/v1/profile/sessions/sign-out-others`).
- Download your data: one JSON file with the account, chats with their questions
  and answers, documents and calculations (`GET /api/v1/profile/export`).
- Delete your account: needs the password and an explicit confirmation; removes
  documents and their files, transactions, findings, questions, calculations and
  chats, strips the name and email, ends every session and emails the old
  address. The audit log keeps its records. Administrators cannot delete their
  own account (`POST /api/v1/profile/closure`).
- The admin overview's four tiles (Accounts, Tax questions, Documents,
  Reconciliations) open their own detailed pages: headline numbers, a 30-day
  trend, breakdowns (for example outcome, verification, language and tax year for
  questions) and the latest 50 entries with a filter. Entries show metadata only,
  never a question's text or a document's values
  (`GET /api/v1/admin/insights/{area}`).
- Google reCAPTCHA ("I'm not a robot") on sign-up and sign-in, verified on the
  server. Off unless `FINBOT_RECAPTCHA_SECRET_KEY` and `VITE_RECAPTCHA_SITE_KEY`
  are set; the privacy policy and the production Content-Security-Policy cover it.
- Filters on the admin dashboard's Users page: role, status (active, suspended,
  locked out, email not confirmed, no consent), sort order, a match count and
  "Clear filters" (`GET /api/v1/admin/users?role=&state=&sort=`).
- Loading states across the site: a branded splash while FinBot starts, a
  progress bar while the next page loads, and a spinner while a page's data arrives.

### Changed
- The landing page moves: "FinBot" floats inside a slowly tilting orbit with a
  light travelling round it, framed by lines that draw outwards; sections and
  cards rise into view as you scroll, one after another. Only opacity and
  transform animate (smooth on modest devices), each item is animated once, and
  everything is still for reduced-motion users.
- The landing page's dark navy security block is now a light glass card like the
  others; the tagline sits under "FinBot" between two fine rules.
- A new logo: the navy "Fb" monogram on its own (no wordmark) in every header and
  the admin rail, and in white on a navy tile for the favicon, chat avatar and
  loading screen. The landing page opens with "FinBot" in large type, in the
  headline's own pairing (display sans "Fin", serif italic "Bot") and ink, with a
  band of light gliding across it now and then (still for reduced-motion users).
- Larger text throughout the landing page.
- A cleaner back button everywhere: a plain arrow in a quiet square, centred on
  the logo beside it with a thin divider between them.

### Fixed
- Unexpected-error log lines no longer vanish in the development console: the
  frame list was logged under `stack`, a key the console renderer expects to be
  text, so it crashed while printing them. It is now logged as `frames`.
- Searching the admin user list for `%` or `_` matched every account.
- QA sweeps that run in CI: every API endpoint is sent hostile input (wrong
  types, huge and empty values, emoji, null bytes, markup, SQL, path traversal,
  ids that are not ids) and must never answer 5xx, and every private endpoint
  must refuse a request without a valid session (`tests/unit/api/test_qa_sweep.py`);
  every page, on a phone and a desktop, signed out and in, must load without a
  console error, fit without sideways scrolling, have a heading and name every
  control (`frontend/tests/e2e/qaSweep.spec.ts`).

### Fixed
- A question of only invisible characters (zero-width spaces) was accepted as a
  real question; it is now refused as blank.
- Errors in the chat said "Please correct the highlighted fields" with nothing
  highlighted; they now say what was wrong ("This question is too long…").
- A too-long chat name or question showed the password message ("Use at most
  72 bytes"); messages now depend on the field.
- Renaming or deleting a chat failed silently; the reason is now shown.
- Full names must be a real name: letters in any script (Urdu, English,
  accented), with spaces, hyphens, apostrophes and full stops between them.
  Digits, symbols, emoji and invisible characters are refused, at sign-up and
  on the profile page, with a plain message; spacing is tidied before saving.
- A "…" menu on each document, import, run or calculation in a chat: "Remove
  from chat" takes the card out of the conversation and keeps the work in the
  account; "Delete permanently…" (documents) asks first, then erases the file
  and its values. New endpoint
  `DELETE /api/v1/conversations/{id}/items/{item_id}`.
- Files added with + wait in the composer as attachment cards (a page preview
  or image thumbnail, the file type and name, and an x to remove), as in Claude.
  Nothing is uploaded until Send, so a question can go with the files; each
  document type keeps its own option in the + menu.
- An admin dashboard for Platform Admins (`/admin`), in its own frame apart from
  the chat, with pages for Overview, Users, Escalations, Activity log, Law &
  rules and Model spend, in the members' own sky-and-cream look with frosted
  panels and readable charts. Administrators
  sign in straight to it and have no chat; the chat has no admin link: platform counts, 30 days
  of activity, the law library, the tax rules' self-checks and the language
  model's spend; a searchable user list with controls to suspend or reinstate
  an account, lift a lockout, sign it out everywhere and change its role;
  escalated questions and findings; and the audit log with filters. Every
  control is audited with the admin as the actor, and an admin cannot suspend,
  sign out or change the role of their own account.
- A suspended account cannot sign in, refresh a session or use an access token
  it already holds (migration 0012).
- `python -m scripts.create_admin` creates or promotes the Platform Admin from
  `FINBOT_ADMIN_EMAIL` and `FINBOT_ADMIN_PASSWORD` at any time.
- Five tax years instead of two: questions and salary tax calculations now
  cover tax years 2023 to 2027. The law for each year comes from the FBR
  edition in force when that year began (the Finance Acts of 2022 to 2026),
  and every version is checked word for word against those editions.

- Everyday messages get a reply: "hello", "what can you do?" or a general
  question is answered briefly in the user's language, labelled as a general
  reply. Questions about Pakistan's tax law are still answered only from
  verified law, and a general reply that states a tax rate, amount, section or
  tax year is withheld.

- Passwords that are easy to make and hard to crack (NIST SP 800-63B): at least
  8 characters of any kind, and strong enough that an attacker would need at
  least ten billion guesses (estimated by zxcvbn) - a random 10-character mix,
  a memorable password with more to it or three words all pass, while two
  words joined by a symbol ("hello@world"), "Password1234!" or
  "Islamabad1947" do not. Not the user's name or email, and
  not leaked in a known data breach (Pwned Passwords; only a five-character
  hash prefix leaves the server). The form shows a strength meter, three plain
  checks and, until the password is strong enough, what to do next.
- A back arrow on every page other than the chat: a bare arrow whose shaft
  stretches as it leads left on hover.

### Changed
- Landing page: a larger logo at the far left, and a transparent header.
- Sign-in and sign-up: the showcase panel is frosted glass over the same sky as
  the rest of the site, with the site's black, white and blue accents.
- Profile: the summary card lines up with the cards below it.
- "Verified answer" is a calm green instead of bright yellow; the law panel that
  opens beside the chat matches the page's colours.
- The "..." menu beside each chat is smaller and never covers its title.
- Tags are a soft sky blue instead of bright yellow, and "Outside what FinBot
  can answer" is a calm card instead of an amber warning.
- The law panel beside the chat is a floating glass sheet with the law in a
  readable serif page and a link to the official text.
- New pages open at their top (the terms and privacy pages opened scrolled down).
- "Reply in English", "say that more simply" and similar requests restate
  FinBot's last reply; figures may be repeated only if that reply had them.

### Fixed
- A calculation from the chat used the current tax year even when another
  year was chosen in the composer.

## [0.4.0] - 2026-11-12

### Added
- A chat-first interface: one chat box for questions, tax calculations and
  reconciliation, with a mode picker and a tax-year picker.
- Uploads from the chat's + menu (salary and withholding certificates, invoices,
  bank statements, bank record files), shown in the conversation as cards that
  follow their progress.
- Conversations saved on the server, with renaming, deleting, pinning and search.
- A landing page, privacy policy, terms of use, status page and a not-found page.
- Redesigned sign-in, registration and profile pages; a new logo.
- Production mode: the API and the worker refuse to start with development
  settings left in place (`docker-compose.prod.yml`, `docs/deployment.md`).
- A release pipeline publishing images to the GitHub Container Registry.
- Monitoring (Prometheus), backups with a restore drill, and a load test.

### Changed
- Answers are drafted and verified by Claude Sonnet 5.5, with a spending budget.
- Dark mode is switched off for now; its styles remain behind a flag.

### Security
- Production refuses example secrets, plain-HTTP addresses, a mail catcher and
  a model provider without its key.
- Image scanning, secret scanning and dependency audits run in CI.

## Before 0.4.0

Milestones M0 to M5 (accounts and documents, reconciliation, tax questions and
calculations) are recorded milestone by milestone in `docs/decisions.md`.
