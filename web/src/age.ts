import type { Menu } from './data.ts';

/** How far to trust a menu's prices: over six months old they may have changed. */
export type Age = 'fresh' | 'aging' | 'outdated';

// Swedish writes dates as 2026-12-25. Not every Safari has Temporal, which would be the usual way.
const DAY = new Intl.DateTimeFormat('sv-SE', { dateStyle: 'short' });

/** The day of a moment, given as `Date.now()` does, where the visitor is. */
export const dayOf = (moment: number): string => DAY.format(moment);

/** The same day some months later, to compare with other dates; "2026-02-31" does no harm there. */
const monthsLater = (date: string, months: number): string => {
  const month = Number(date.slice(5, 7)) - 1 + months;
  const year = Number(date.slice(0, 4)) + Math.floor(month / 12);
  const inYear = String((month % 12) + 1).padStart(2, '0');
  return `${year}-${inYear}${date.slice(7)}`;
};

export const ageOf = ({ changed }: Pick<Menu, 'changed'>, today: string): Age => {
  if (today > monthsLater(changed, 12)) {
    return 'outdated';
  }
  return today > monthsLater(changed, 6) ? 'aging' : 'fresh';
};
