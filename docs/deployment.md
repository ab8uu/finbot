# Deploying FinBot

This guide takes FinBot from this repository to a public HTTPS address on one Linux server, then covers releases, upgrades and rollbacks. Day-to-day running (backups, restores, monitoring, capacity) is in [operations.md](operations.md).

## What you need

| Item | Minimum | Why |
|---|---|---|
| A Linux server (Ubuntu 24.04 LTS) | 4 vCPU, 16 GB RAM, 80 GB SSD | The worker holds the OCR, PII and embedding models (about 5 GB of RAM); the stores need the rest. |
| Docker Engine with the Compose plugin | current | Everything runs in containers. |
| A domain name | e.g. `finbot.example.pk` | Caddy obtains its HTTPS certificate from Let's Encrypt for it. |
| A mail service with SMTP | any (Amazon SES, Mailgun, Zoho, your host's) | Confirmation and password-reset emails. |
| An Anthropic API key with prepaid credit | | Drafting and verifying answers. Set a spend limit in the Anthropic console as well. |

Open ports 80 and 443 only. Point the domain's `A` (and `AAAA`) record at the server before the first start, or the certificate cannot be issued.

## First deployment

```bash
git clone https://github.com/ab8uu/finbot.git && cd finbot
cp .env.example .env
```

Fill in `.env`:

1. **Secrets.** Replace every `change-me` value, generating each with the command beside it. Production refuses to start while any example value is left. Store the master key and the identifier key in a password manager too: a backup cannot be decrypted without them (operations.md, "Secrets").
2. **Address.** `FINBOT_SITE_ADDRESS=finbot.example.pk`.
3. **Mail.** `FINBOT_MAIL_HOST`, `FINBOT_MAIL_PORT`, `FINBOT_MAIL_USERNAME`, `FINBOT_MAIL_PASSWORD` and `FINBOT_MAIL_FROM` (an address on your domain, with SPF and DKIM set up at the mail service).
4. **Model.** `FINBOT_ANTHROPIC_API_KEY`, and `FINBOT_LLM_BUDGET_USD` below your credit.
5. **First admin.** `FINBOT_ADMIN_EMAIL` and `FINBOT_ADMIN_PASSWORD`. If the database was first migrated without them, run `docker compose run --rm api python -m scripts.create_admin` afterwards. The admin signs in as usual and finds the Admin dashboard in the sidebar.

Then start it. To build on the server:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

Or, to run released images instead of building (needs no build tools on the server):

```bash
export FINBOT_IMAGE_REPO=ghcr.io/ab8uu FINBOT_VERSION=v0.4.0   # or put both in .env
docker compose -f docker-compose.yml -f docker-compose.prod.yml pull
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

The first start downloads about 3.8 GB of model weights and publishes the knowledge base; allow 10 to 20 minutes. Follow it with `docker compose logs -f migrate prepare-models publish-knowledge-base api worker`.

### Check it

- `https://finbot.example.pk/api/v1/health/ready` answers `ready`, listing every store.
- `https://finbot.example.pk/status` shows every service up.
- Register an account: the confirmation email arrives, and its link opens your domain.
- Ask a question and get a verified answer.

If the API or the worker exits at once, read its log: in production it names every setting that is unsafe or missing (`unsafe for production: ...`) and refuses to start until it is fixed.

## What production mode changes

`docker-compose.prod.yml` sets `FINBOT_ENVIRONMENT=production`, which makes the API and the worker refuse to start when (`finbot.config.production_problems`):

- a secret or the database password is still an example value;
- cookies would be sent over plain HTTP, or the public address or an allowed origin is not `https://`;
- email would go to MailHog or localhost;
- the model provider is `recorded`, or has no API key.

It also restarts every long-running service on failure, caps each container's logs at 100 MB, and runs no MailHog.

## Releasing a version

1. Add the changes under `## [Unreleased]` in [CHANGELOG.md](../CHANGELOG.md) in the same pull request as the change (keep doing this as FinBot grows).
2. When releasing, rename that section to the new version and date, and bump `version` in `backend/pyproject.toml` and `frontend/package.json` (`uv lock` after the first).
3. Merge to `main`, wait for `ci` to pass, then tag the merge commit:

   ```bash
   git tag v0.5.0 && git push origin v0.5.0
   ```

The `release` workflow builds both images, scans them, pushes them to `ghcr.io/ab8uu/finbot-backend` and `finbot-frontend` (tagged with the version and `latest`) and creates the GitHub release from the changelog. The packages are private until you make them public on GitHub; to pull private ones, `docker login ghcr.io` on the server with a token that can read packages.

## Upgrading the server

```bash
deploy/backup.sh                               # always back up first
git pull                                       # compose files and deploy scripts
export FINBOT_VERSION=v0.5.0
docker compose -f docker-compose.yml -f docker-compose.prod.yml pull
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

`migrate` runs the database migrations before the API and the worker start. Users stay signed in across an upgrade; work queued during it resumes when the worker is back.

## Rolling back

To go back to the previous version, set `FINBOT_VERSION` to it and `up -d` again. If the newer version migrated the database, restore the backup taken before the upgrade (operations.md, "Restoring") rather than running old code against a newer schema.

## Before going public

- Have the [privacy policy and terms](../frontend/src/routes/LegalPage.tsx) reviewed by a lawyer, and add a contact address for data requests.
- Schedule `deploy/backup.sh` daily with an off-site copy, and the restore drill weekly (operations.md).
- Turn on monitoring (`--profile monitoring`) and an uptime check against `/api/v1/health/ready`.
- Load-test at the expected traffic (`scripts/load_test.py`, operations.md "Capacity").
- Create reCAPTCHA v2 ("I'm not a robot" checkbox) keys for your domain at https://www.google.com/recaptcha/admin; set `FINBOT_RECAPTCHA_SECRET_KEY` on the server and build the frontend image with `--build-arg VITE_RECAPTCHA_SITE_KEY=...`. Never deploy Google's test keys.
- Confirm the Anthropic spend limit and `FINBOT_LLM_BUDGET_USD` match what you are prepared to pay.
