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
          'postgresql+asyncpg://finbot:finbot-dev-only@localhost:5432/finbot',
        FINBOT_NEO4J_PASSWORD: process.env.FINBOT_NEO4J_PASSWORD ?? 'finbot-dev-only',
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
