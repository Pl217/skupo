import type { Copy, History, Item, PricePoint } from './data.ts';

/** The price that applied on a date: the last one noted until then. */
const pointOn = (history: History, date: string): PricePoint => {
  let found: PricePoint = history[0];
  for (const point of history) {
    if (point.date <= date) {
      found = point;
    }
  }
  return found;
};

export const latest = (history: History): PricePoint => pointOn(history, '9999-12-31');

/**
 * How much dearer `to` is than `from`: 0.5 is 50% more. Portions of different sizes are
 * compared per gram or millilitre; undefined when a weight meets a volume.
 */
export const change = (from: PricePoint, to: PricePoint): number | undefined => {
  if (from.size === undefined || to.size === undefined) {
    return to.price / from.price - 1;
  }
  if (from.size.unit !== to.size.unit) {
    return;
  }
  return to.price / to.size.amount / (from.price / from.size.amount) - 1;
};

const median = (values: readonly number[]): number | undefined => {
  const sorted = values.toSorted((a, b) => a - b);
  const lower = sorted[Math.ceil(sorted.length / 2) - 1];
  const upper = sorted[Math.floor(sorted.length / 2)];
  if (lower === undefined || upper === undefined) {
    return;
  }
  return (lower + upper) / 2;
};

export type TrendPoint = { date: string; change: number; dishes: number };

/**
 * The typical (median) change since the first copy, at each copy's date. Only items that were
 * on the first menu and still are on the later one count, so new dishes do not distort it.
 */
export const trend = (copies: readonly [Copy, ...Copy[]], items: readonly Item[]): TrendPoint[] => {
  const start = copies[0].date;
  const original = items.filter((item) => item.history[0].date === start);
  return copies.flatMap(({ date }) => {
    const changes = original
      .filter((item) => item.gone === undefined || item.gone > date)
      .map((item) => change(item.history[0], pointOn(item.history, date)))
      .filter((value) => value !== undefined);
    const typical = median(changes);
    return typical === undefined ? [] : [{ date, change: typical, dishes: changes.length }];
  });
};

/** A date as a number of years, close enough to place it on a chart. */
export const yearOf = (date: string): number => {
  const [year = 0, month = 1, day = 1] = date.split('-').map(Number);
  return year + (month - 1) / 12 + (day - 1) / 365;
};

/** The yearly rate that adds up to `total` over the years between two dates. */
export const perYear = (total: number, from: string, to: string): number =>
  (1 + total) ** (1 / (yearOf(to) - yearOf(from))) - 1;
