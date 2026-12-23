// Shared Vitest settings. A project's vitest.config.ts uses them as they are:
//   export { default } from './standards/ts/vitest.base.ts';
// or, to add project settings, merges them:
//   export default mergeConfig(base, defineConfig({ test: { ... } }));
// Browser projects use templates/vitest.config.browser.ts, which builds on the two named
// exports below.
import { fileURLToPath } from 'node:url';
import { defineConfig, type ViteUserConfig } from 'vitest/config';

type TestConfig = NonNullable<ViteUserConfig['test']>;

// Rules for every test run (each Vitest project needs them, so they are exported).
export const testRules = {
  // A committed `.only` would silently skip every other test.
  allowOnly: false,
  // Each run uses a new random order of files and tests, so a test that depends on another
  // one's leftovers fails. Rerun a failure in the same order with --sequence.seed=<seed>.
  sequence: { shuffle: true },
  // Mocks, stubbed globals and stubbed environment variables are reset before each test;
  // vitest.setup.ts turns fake timers off after each one.
  restoreMocks: true,
  unstubGlobals: true,
  unstubEnvs: true,
  setupFiles: [fileURLToPath(new URL('vitest.setup.ts', import.meta.url))],
} satisfies TestConfig;

// 100% of lines, branches, functions and statements, counted over every file in src/:
// a file that no test imports counts as uncovered, not as missing from the report.
export const coverage: NonNullable<TestConfig['coverage']> = {
  enabled: true,
  provider: 'v8',
  include: ['src/**/*.{ts,tsx}'],
  thresholds: { 100: true },
  reporter: ['text'],
};

export default defineConfig({
  test: {
    ...testRules,
    include: ['tests/**/*.test.{ts,tsx}'],
    coverage,
  },
});
