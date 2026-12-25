import { expect, test } from 'vitest';
import { dayOf } from '../../src/age.ts';

test('every browser writes a day as the menus do', () => {
  expect(dayOf(Date.parse('2026-03-05T12:00:00Z'))).toBe('2026-03-05');
});
