// Runs in every test file (vitest.base.ts lists it in setupFiles). Vitest's settings reset
// mocks, stubbed globals and environment variables, but not fake timers: without this, a test
// that forgets vi.useRealTimers() leaves them on for whichever test the shuffle runs next.
import { afterEach, vi } from 'vitest';

afterEach(() => {
  vi.useRealTimers();
});
