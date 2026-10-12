// ESLint flat config. The boundaries rules are the frontend's version of the
// backend import-linter contracts (brief section 4, FEATURE-FOLDER RULE):
// a feature may import from shared/ but never from another feature.
import js from '@eslint/js';
import { defineConfig } from 'eslint/config';
import boundaries from 'eslint-plugin-boundaries';
import reactHooks from 'eslint-plugin-react-hooks';
import globals from 'globals';
import tseslint from 'typescript-eslint';

// Production code: a feature may use shared code and its own files, never
// another feature; shared code may never reach into a feature.
const PRODUCTION_POLICIES = [
  {
    from: { element: { type: 'feature' } },
    allow: [
      { to: { element: { type: 'shared' } } },
      {
        to: {
          element: {
            type: 'feature',
            captured: { feature: '{{ from.element.captured.feature }}' },
          },
        },
      },
    ],
  },
  {
    from: { element: { type: 'shared' } },
    allow: { to: { element: { type: 'shared' } } },
  },
  {
    from: { element: { type: 'routes' } },
    allow: { to: { element: { type: ['feature', 'shared', 'routes'] } } },
  },
  {
    from: { element: { type: 'test-support' } },
    allow: { to: { element: { type: ['shared', 'test-support'] } } },
  },
];

// Test files may additionally use the helpers in src/test; production code may not.
const TEST_FILE_POLICIES = [
  ...PRODUCTION_POLICIES,
  {
    from: { element: { type: ['feature', 'shared', 'routes'] } },
    allow: { to: { element: { type: 'test-support' } } },
  },
];

export default defineConfig(
  {
    ignores: [
      'dist',
      'coverage',
      'playwright-report',
      'test-results',
      'src/shared/lib/apiTypes.ts',
    ],
  },
  js.configs.recommended,
  ...tseslint.configs.strictTypeChecked,
  {
    languageOptions: {
      globals: globals.browser,
      parserOptions: {
        projectService: { allowDefaultProject: ['eslint.config.js'] },
        tsconfigRootDir: import.meta.dirname,
      },
    },
    plugins: { 'react-hooks': reactHooks, boundaries },
    settings: {
      'boundaries/include': ['src/**/*'],
      // Without a resolver that knows .ts/.tsx, imports stay unresolved and the
      // dependency rule silently checks nothing.
      'import/resolver': { node: { extensions: ['.ts', '.tsx', '.js', '.jsx'] } },
      'boundaries/elements': [
        { type: 'feature', pattern: 'src/features/*', capture: ['feature'] },
        { type: 'shared', pattern: 'src/shared' },
        { type: 'routes', pattern: 'src/routes' },
        { type: 'test-support', pattern: 'src/test' },
      ],
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
      'boundaries/dependencies': [
        'error',
        {
          default: 'disallow',
          policies: PRODUCTION_POLICIES,
        },
      ],
    },
  },
  {
    files: ['src/**/*.test.{ts,tsx}'],
    rules: {
      'boundaries/dependencies': ['error', { default: 'disallow', policies: TEST_FILE_POLICIES }],
    },
  },
  {
    files: ['*.config.{js,ts}', 'tests/**/*.ts'],
    languageOptions: { globals: globals.node },
  },
);
