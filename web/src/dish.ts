import type { Item, PricePoint } from './data.ts';
import { el } from './dom.ts';
import { change, latest } from './prices.ts';
import { dateText, monthText, percentText, priceText, sizeText } from './text.ts';

const sizeOf = (point: PricePoint): string =>
  point.size === undefined ? '' : ` ${sizeText(point.size)}`;

/** How much dearer an item is than when it was first seen; 0 for one that cannot be compared. */
export const itemChange = (item: Item): number =>
  change(item.history[0], latest(item.history)) ?? 0;

/** The day of a change, or the days between which it happened. */
const whenText = ({ date, after }: PricePoint): string =>
  after === undefined ? dateText(date) : `između ${dateText(after)} i ${dateText(date)}`;

/** One line of a menu; a price that has changed opens to its history. */
export const dishRow = (item: Item, note = ''): HTMLLIElement => {
  const now = latest(item.history);
  const total = change(item.history[0], now);
  const line = el(
    'div',
    { class: 'line' },
    el('span', { class: 'name' }, item.name, ' ', el('small', {}, sizeOf(now).trim())),
    el('span', { class: 'dots' }),
    el('span', { class: 'price' }, priceText(now.price)),
  );
  const changed = item.history.length > 1 && total !== undefined;
  const since = changed
    ? `${percentText(total)} od ${monthText(item.history[0].date)}`
    : `ista cena ${now.after === undefined ? '' : 'bar '}od ${monthText(now.date)}`;
  const gone = item.gone === undefined ? '' : `, skinuto do ${monthText(item.gone)}`;
  const about = el('div', { class: 'about' }, el('span', {}, note), el('span', {}, since + gone));
  if (item.history.length === 1) {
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
