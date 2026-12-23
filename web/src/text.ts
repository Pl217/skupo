import type { Size } from './data.ts';

// Everything a visitor reads is in Serbian, Latin script.

const MONTHS = [
  'januara',
  'februara',
  'marta',
  'aprila',
  'maja',
  'juna',
  'jula',
  'avgusta',
  'septembra',
  'oktobra',
  'novembra',
  'decembra',
] as const;

const LETTERS: Readonly<Record<string, string>> = {
  ...Object.fromEntries(
    [...'абвгдежзијклмнопрстћуфхцчш'].map((letter, at) => [
      letter,
      'abvgdezzijklmnoprstcufhccs'.charAt(at),
    ]),
  ),
  ђ: 'dj',
  đ: 'dj',
  љ: 'lj',
  њ: 'nj',
  џ: 'dz',
};

const LETTER = /[а-џđ]/gu;
const ACCENTS = /\p{Mark}/gu;
const NUMBER = new Intl.NumberFormat('sr-Latn-RS', { maximumFractionDigits: 2 });

/** Spells a text so that a search ignores case, accents and Cyrillic or Latin script. */
export const fold = (text: string): string =>
  text
    .toLowerCase()
    .replaceAll(LETTER, (letter) => LETTERS[letter] ?? letter)
    .normalize('NFD')
    .replaceAll(ACCENTS, '');

const monthOf = (date: string): string => `${MONTHS[Number(date.slice(5, 7)) - 1]}`;

/** "juna 2018.", to follow "od". */
export const monthText = (date: string): string => `${monthOf(date)} ${date.slice(0, 4)}.`;

/** "19. juna 2018." */
export const dateText = (date: string): string => `${Number(date.slice(8))}. ${monthText(date)}`;

export const priceText = (price: number): string => `${NUMBER.format(price)} din.`;

export const percentText = (value: number): string => {
  const percent = Math.round(value * 100);
  if (percent === 0) {
    return '0%';
  }
  return `${percent > 0 ? '+' : '−'}${NUMBER.format(Math.abs(percent))}%`;
};

export const sizeText = ({ amount, unit }: Size): string => {
  if (amount < 1000) {
    return `${NUMBER.format(amount)} ${unit}`;
  }
  return `${NUMBER.format(amount / 1000)} ${unit === 'g' ? 'kg' : 'l'}`;
};
