import { expect, test } from 'vitest';
import { dateText, fold, monthText, percentText, priceText, sizeText } from '../src/text.ts';

test.each([
  ['ĆEVAPI', 'cevapi'],
  ['Ћевапи', 'cevapi'],
  ['Đuveč', 'djuvec'],
  ['Њоке са џемом', 'njoke sa dzemom'],
  ['Борщ', 'borщ'],
])('%s is found as %s', (text, expected) => {
  expect(fold(text)).toBe(expected);
});

test('writes dates in Serbian', () => {
  expect(dateText('2018-06-09')).toBe('9. juna 2018.');
  expect(monthText('2026-12-23')).toBe('decembra 2026.');
});

test('writes prices with a dot between thousands', () => {
  expect(priceText(12_790)).toBe('12.790 din.');
});

test.each([
  [0.814, '+81%'],
  [-0.05, '−5%'],
  [0.004, '0%'],
])('writes %f as %s', (value, expected) => {
  expect(percentText(value)).toBe(expected);
});

test.each([
  [{ amount: 330, unit: 'ml' }, '330 ml'],
  [{ amount: 1500, unit: 'g' }, '1,5 kg'],
  [{ amount: 20_000, unit: 'ml' }, '20 l'],
] as const)('writes the size %o as %s', (size, expected) => {
  expect(sizeText(size)).toBe(expected);
});
