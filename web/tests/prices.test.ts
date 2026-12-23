import { expect, test } from 'vitest';
import type { Copy, Item, PricePoint, Size } from '../src/data.ts';
import { change, latest, perYear, trend } from '../src/prices.ts';

const grams = (amount: number): Size => ({ amount, unit: 'g' });
const at = (price: number, size?: Size): PricePoint => ({
  date: '2024-01-01',
  price,
  ...(size && { size }),
});
const copies: [Copy, ...Copy[]] = [
  { date: '2020-01-01', origin: 'archive' },
  { date: '2022-01-01', origin: 'archive' },
  { date: '2024-01-01', origin: 'site' },
];
const item = (prices: [number, number?, number?], extra: Partial<Item> = {}): Item => ({
  id: 'a',
  name: 'A',
  kind: 'food',
  history: [
    { date: '2020-01-01', price: prices[0] },
    ...(prices[1] === undefined ? [] : [{ date: '2022-01-01', price: prices[1] }]),
    ...(prices[2] === undefined ? [] : [{ date: '2024-01-01', price: prices[2] }]),
  ],
  ...extra,
});

test.each([
  ['the price when no size is known', at(100), at(150, grams(200)), 0.5],
  ['the price per gram when the portion changed', at(100, grams(100)), at(300, grams(200)), 0.5],
])('compares %s', (_, from, to, expected) => {
  expect(change(from, to)).toBeCloseTo(expected);
});

test('does not compare a weight with a volume', () => {
  expect(change(at(100, grams(100)), at(100, { amount: 100, unit: 'ml' }))).toBeUndefined();
});

test('the latest price is the last one noted', () => {
  expect(latest(item([100, 110, 120]).history).price).toBe(120);
});

test('the trend is the median change of the items that were there from the start', () => {
  const items = [
    item([100, 110, 200]),
    item([100, 120]),
    item([100, 150, 300], { gone: '2024-01-01' }),
    item([1], { history: [{ date: '2022-01-01', price: 900 }] }),
  ];

  expect(trend(copies, items)).toEqual([
    { date: '2020-01-01', change: 0, dishes: 3 },
    { date: '2022-01-01', change: expect.closeTo(0.2), dishes: 3 },
    { date: '2024-01-01', change: expect.closeTo(0.6), dishes: 2 },
  ]);
});

test('there is no trend without items to compare', () => {
  expect(trend(copies, [])).toEqual([]);
});

test('spreads a change over the years', () => {
  expect(perYear(0.21, '2020-01-01', '2022-01-01')).toBeCloseTo(0.1);
});
