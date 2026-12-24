import { expect, test } from 'vitest';
import { openStorage } from '../../src/storage.ts';

test('choices are kept in the browser', () => {
  expect(openStorage(window)).toBe(localStorage);
});

test('blocked storage is no reason to fail', () => {
  const blocked = {
    get localStorage(): Storage {
      throw new DOMException('denied', 'SecurityError');
    },
  };

  expect(openStorage(blocked)).toBeNull();
});
