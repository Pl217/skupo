// Some menus are in Cyrillic. The data keeps their spelling; the site shows everything in Latin.

const SMALL: Readonly<Record<string, string>> = {
  ...Object.fromEntries(
    [...'абвгдђежзијклмнопрстћуфхцчш'].map((letter, at) => [
      letter,
      'abvgdđežzijklmnoprstćufhcčš'.charAt(at),
    ]),
  ),
  љ: 'lj',
  њ: 'nj',
  џ: 'dž',
};

const LETTER = /[Ђ-џ]/gu;
const PAIR_IN_CAPITALS = /[ЉЊЏ](?=\p{Lu})|(?<=\p{Lu})[ЉЊЏ](?!\p{Ll})/gu;
// Latin letters typed inside a Cyrillic word because they look the same.
const LOOKALIKE = /[BCHPXcpxy](?=[Ђ-џ])|(?<=[Ђ-џ])[BCHPXcpxy]/gu;
const TYPED = 'BCHPXcpxy';
const MEANT = 'VSNRHsrhu';

const small = (letter: string): string => SMALL[letter.toLowerCase()] ?? letter;

const spell = (letter: string): string => {
  const latin = small(letter);
  return letter === letter.toLowerCase() || latin === letter
    ? latin
    : latin.charAt(0).toUpperCase() + latin.slice(1);
};

/** Writes Serbian Cyrillic in Latin script: "Љута" is "Ljuta" and "ЉУТА" is "LJUTA". */
export const latin = (text: string): string =>
  text
    .replaceAll(LOOKALIKE, (letter) => MEANT.charAt(TYPED.indexOf(letter)))
    .replaceAll(PAIR_IN_CAPITALS, (letter) => small(letter).toUpperCase())
    .replaceAll(LETTER, spell);
