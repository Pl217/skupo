import { expect, test, vi } from 'vitest';
import { readJson } from '../../src/read.ts';

test('a missing file is an error', async () => {
  vi.stubGlobal('fetch', () => Promise.resolve(new Response('', { status: 404 })));

  await expect(readJson('menus/nema.json')).rejects.toThrow('menus/nema.json: 404');
});
