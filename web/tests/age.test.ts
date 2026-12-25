import { expect, test } from 'vitest';
import { ageOf } from '../src/age.ts';

test.each([
  ['2025-08-31', '2025-09-01', 'fresh'],
  ['2025-08-31', '2026-02-28', 'fresh'],
  ['2025-08-31', '2026-03-01', 'aging'],
  ['2025-08-31', '2026-08-31', 'aging'],
  ['2025-08-31', '2026-09-01', 'outdated'],
  ['2025-06-15', '2025-12-15', 'fresh'],
  ['2025-06-15', '2025-12-16', 'aging'],
])('a menu of %s is on %s %s', (changed, today, age) => {
  expect(ageOf({ changed }, today)).toBe(age);
});
