import { readFile } from 'node:fs/promises';
import { expect, test } from 'vitest';
import { loadMenu, loadPlaces, type ReadJson } from '../src/data.ts';

const place = {
  slug: 'izvor',
  name: 'Izvor',
  address: 'Ulica 1',
  url: 'https://izvor.example/meni',
  reader: 'price_at_end',
};

const files =
  (content: Record<string, unknown>): ReadJson =>
  (path) =>
    Promise.resolve(content[path]);

test('reads a menu with its sizes', async () => {
  const read = files({
    'menus/izvor.json': {
      copies: [{ date: '2024-01-01', origin: 'archive' }],
      items: [
        {
          id: 'loza',
          name: 'Loza',
          kind: 'drink',
          history: [
            { date: '2024-01-01', price: 200, size: '30 ml' },
            { date: '2025-01-01', price: 260, size: '37.5 g' },
          ],
        },
      ],
    },
  });

  const menu = await loadMenu(read, 'izvor');

  expect(menu.items[0]?.history.map((point) => point.size)).toEqual([
    { amount: 30, unit: 'ml' },
    { amount: 37.5, unit: 'g' },
  ]);
});

test.each([
  ['an unknown field', { ...place, adress: 'Ulica 1' }],
  ['a link that is not https', { ...place, url: 'javascript:alert(1)' }],
  ['a slug that is a path', { ...place, slug: '../secret' }],
])('rejects a place with %s', async (_, wrong) => {
  await expect(loadPlaces(files({ 'places.json': [wrong] }))).rejects.toThrow();
});

test("reads the project's own files", async () => {
  const read: ReadJson = async (path) =>
    JSON.parse(await readFile(new URL(`../../data/${path}`, import.meta.url), 'utf8'));

  const places = await loadPlaces(read);
  const menus = await Promise.all(places.map(({ slug }) => loadMenu(read, slug)));

  expect(places.length).toBeGreaterThan(0);
  expect(menus.every((menu) => menu.items.length > 0)).toBe(true);
});

test('shows a Cyrillic menu in Latin', async () => {
  const history = [{ date: '2024-01-01', price: 700 }];
  const read = files({
    'menus/izvor.json': {
      copies: [{ date: '2024-01-01', origin: 'site' }],
      items: [{ id: 'cevapi', name: 'Ћевапи', kind: 'food', section: 'Роштиљ', history }],
    },
  });

  const menu = await loadMenu(read, 'izvor');

  expect(menu.items[0]).toMatchObject({ id: 'cevapi', name: 'Ćevapi', section: 'Roštilj' });
});
