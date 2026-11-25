import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

// Coverage floor from brief section 9: frontend 70%.
const FRONTEND_COVERAGE_FLOOR = 70;

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    // Unit tests never load Google's reCAPTCHA, whatever .env.local says.
    env: { VITE_RECAPTCHA_SITE_KEY: '' },
    include: ['src/**/*.test.{ts,tsx}'],
    coverage: {
      provider: 'v8',
      include: ['src/**/*.{ts,tsx}'],
      exclude: [
        'src/**/*.test.{ts,tsx}',
        'src/test/**',
        'src/main.tsx',
        'src/shared/lib/apiTypes.ts',
      ],
      thresholds: {
        lines: FRONTEND_COVERAGE_FLOOR,
        branches: FRONTEND_COVERAGE_FLOOR,
        functions: FRONTEND_COVERAGE_FLOOR,
        statements: FRONTEND_COVERAGE_FLOOR,
      },
    },
  },
});
