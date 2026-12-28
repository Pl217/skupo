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
      copies: [
        { date: '2024-01-01', origin: 'archive' },
        { date: '2025-01-01', origin: 'site' },
      ],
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
  ['photos and a link', { ...place, photos: true }],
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

const datedMenu = (copies: unknown[], pointDate: string): ReadJson =>
  files({
    'menus/izvor.json': {
      copies,
      items: [
        {
          id: 'supa',
          name: 'Supa',
          kind: 'food',
          gone: '2026-03-03',
          history: [
            { date: '2024-01-01', price: 200 },
            { date: pointDate, price: 250 },
          ],
        },
      ],
    },
  });

test('dates a change by when the menu was edited, or else between two copies', async () => {
  const copies = [
    { date: '2024-01-01', origin: 'archive', edited: '2023-10-10' },
    { date: '2025-02-02', origin: 'archive', last_seen: '2025-03-03' },
    { date: '2025-04-04', origin: 'archive' },
    { date: '2026-03-03', origin: 'site', edited: '2025-12-12', last_seen: '2026-04-04' },
  ];

  const menu = await loadMenu(datedMenu(copies, '2025-02-02'), 'izvor');

  expect(menu.checked).toBe('2026-04-04');
  expect(menu.copies).toEqual([
    { date: '2023-10-10' },
    { date: '2025-02-02', after: '2024-01-01' },
    { date: '2025-04-04', after: '2025-03-03' },
    { date: '2025-12-12' },
  ]);
  expect(menu.items[0]).toMatchObject({
    gone: '2025-12-12',
    history: [
      { date: '2023-10-10', price: 200 },
      { date: '2025-02-02', after: '2024-01-01', price: 250 },
    ],
  });
});

test('rejects a date without a copy of the menu', async () => {
  const copies = [{ date: '2024-01-01', origin: 'site' }];

  await expect(loadMenu(datedMenu(copies, '2025-02-02'), 'izvor')).rejects.toThrow(
    'no copy of the menu on 2026-03-03',
  );
});

test('a change found on a day when the old menu was seen too has just that day', async () => {
  const copies = [
    { date: '2024-01-01', origin: 'site', last_seen: '2024-02-02' },
    { date: '2024-02-02', origin: 'site' },
  ];
  const read = files({ 'menus/izvor.json': { copies, items: [] } });

  expect((await loadMenu(read, 'izvor')).copies).toEqual([
    { date: '2024-01-01' },
    { date: '2024-02-02' },
  ]);
});
