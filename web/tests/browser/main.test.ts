import { expect, test, vi } from 'vitest';

test('loading the page shows the places', async () => {
  const download = vi.fn<typeof fetch>(() => Promise.resolve(Response.json([])));
  vi.stubGlobal('fetch', download);

  await import('../../src/main.ts');

  expect(document.querySelector('main h1')?.textContent).toContain('niški restorani');
  expect(download).toHaveBeenCalledExactlyOnceWith(new URL('places.json', document.baseURI));
});
