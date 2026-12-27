import type { Item, PricePoint } from './data.ts';
import { el } from './dom.ts';
import { change, latest } from './prices.ts';
import { dateText, monthText, percentText, priceText, sizeText } from './text.ts';

const sizeOf = (point: PricePoint): string =>
  point.size === undefined ? '' : ` ${sizeText(point.size)}`;

/** How much more expensive an item is than when it was first seen. */
export const itemChange = (item: Item): number => change(item.history[0], latest(item.history));

/** The day of a change, or the days between which it happened. */
const whenText = ({ date, after }: PricePoint): string =>
  after === undefined ? dateText(date) : `između ${dateText(after)} i ${dateText(date)}`;

/** How long a price has held, or how much it rose; up to `until` when nothing newer is known. */
const sinceText = (item: Item, until?: string): string => {
  const now = latest(item.history);
  if (item.gone === undefined && now.date === until && item.history.length === 1) {
    return `cena iz ${monthText(until)}`;
  }
  const end = item.gone === undefined && until !== undefined ? ` do ${monthText(until)}` : '';
  return item.history.length > 1
    ? `${percentText(itemChange(item))} od ${monthText(item.history[0].date)}${end}`
    : `ista cena ${now.after === undefined ? '' : 'bar '}od ${monthText(now.date)}${end}`;
};

/**
 * One line of a menu; a price that has changed opens to its history. `until` is the day of an
 * old menu, after which its prices are not known. For a dish from a photo that is the photo's.
 */
export const dishRow = (
  item: Item,
  { note = '', until }: { note?: string; until?: string | undefined } = {},
): HTMLLIElement => {
  const now = latest(item.history);
  const line = el(
    'div',
    { class: 'line' },
    el('span', { class: 'name' }, item.name, ' ', el('small', {}, sizeOf(now).trim())),
    el('span', { class: 'dots' }),
    el('span', { class: 'price' }, priceText(now.price)),
  );
  const changed = item.history.length > 1;
  const gone = item.gone === undefined ? '' : `, skinuto do ${monthText(item.gone)}`;
  const photo = item.photo === undefined ? '' : ', sa fotografije jelovnika';
  const about = el(
    'div',
    { class: 'about' },
    el('span', {}, note),
    el('span', {}, sinceText(item, item.photo ?? until) + gone + photo),
  );
  if (!changed) {
    return el('li', { class: 'dish' }, line, about);
  }
  const history = item.history.map((point) =>
    el('li', {}, `${whenText(point)} `, el('b', {}, priceText(point.price)), sizeOf(point)),
  );
  return el(
    'li',
    { class: 'dish' },
    el('details', {}, el('summary', {}, line, about), el('ol', {}, ...history)),
  );
};
