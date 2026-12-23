import { expect, test } from 'vitest';
import { latin } from '../src/script.ts';

test.each([
  ['Ђувеч, ћевапи и шљиве', 'Đuveč, ćevapi i šljive'],
  ['Љута њушка, Џем', 'Ljuta njuška, Džem'],
  ['ГОВЕЂА ЉУТА, СИР И ЏЕМ, КОЊ', 'GOVEĐA LJUTA, SIR I DŽEM, KONJ'],
  ['ПИЦЕ (33цм)', 'PICE (33cm)'],
  ['Бела Pizza', 'Bela Pizza'],
  ['Тамјаника Pај', 'Tamjanika Raj'],
  ['Борщ', 'Borщ'],
  ['Ćevapi 10 kom', 'Ćevapi 10 kom'],
])('%s is shown as %s', (text, expected) => {
  expect(latin(text)).toBe(expected);
});
