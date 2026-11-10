import { defineConfig, devices } from '@playwright/test';

// The e2e suite runs the REAL backend and frontend together. From M1 it grows
// into the brief section 1 acceptance run, driven by backend/tests/fixtures/demo.
const BACKEND_PORT = 8000;
const FRONTEND_PORT = 5173;
const SERVER_START_TIMEOUT_MS = 120_000;
const isCi = Boolean(process.env.CI);

export default defineConfig({
  testDir: './tests/e2e',
  fullyParallel: false,
  forbidOnly: isCi,
  retries: 0, // a flaky test is fixed or deleted, never retried (brief section 9)
  reporter: isCi ? [['html', { open: 'never' }], ['list']] : 'list',
  use: {
    baseURL: `http://localhost:${String(FRONTEND_PORT)}`,
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: `uv run --directory ../backend uvicorn finbot.main:create_app --factory --port ${String(BACKEND_PORT)}`,
      url: `http://localhost:${String(BACKEND_PORT)}/api/v1/health/live`,
      reuseExistingServer: !isCi,
      timeout: SERVER_START_TIMEOUT_MS,
      env: {
        // Local defaults point at the docker compose stores; CI overrides them.
        FINBOT_ENVIRONMENT: 'test',
        FINBOT_DATABASE_URL:
          process.env.FINBOT_DATABASE_URL ??
          'postgresql+asyncpg://finbot:finbot-dev-only@127.0.0.1:5432/finbot',
        FINBOT_NEO4J_PASSWORD: process.env.FINBOT_NEO4J_PASSWORD ?? 'finbot-dev-only',
        FINBOT_JWT_SECRET:
          process.env.FINBOT_JWT_SECRET ?? 'finbot-dev-only-jwt-secret-of-at-least-32-bytes',
        // The e2e stack serves plain http, where browsers drop Secure cookies.
        FINBOT_REFRESH_COOKIE_SECURE: 'false',
        FINBOT_DOCUMENT_MASTER_KEY:
          process.env.FINBOT_DOCUMENT_MASTER_KEY ?? 'ZmluYm90LWRldi1vbmx5LW1hc3Rlci1rZXktMzItYnk=',
        FINBOT_IDENTIFIER_HMAC_KEY:
          process.env.FINBOT_IDENTIFIER_HMAC_KEY ?? 'finbot-dev-only-identifier-key-of-32-bytes',
        FINBOT_PASSWORD_HASH_ROUNDS: process.env.FINBOT_PASSWORD_HASH_ROUNDS ?? '4',
      },
    },
    {
      command: `pnpm dev --port ${String(FRONTEND_PORT)}`,
      url: `http://localhost:${String(FRONTEND_PORT)}`,
      reuseExistingServer: !isCi,
      timeout: SERVER_START_TIMEOUT_MS,
    },
  ],
});
